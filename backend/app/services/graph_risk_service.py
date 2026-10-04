"""
Phase 3 — Graph-Based Cross-Account Risk Analysis
==================================================
Novel Contribution: Temporal-Structural Cheque Fraud Graph (TSCFG)

Architecture:
  - Nodes: accounts, payees, MICR routing codes
  - Edges: cheque presentations (amount, date, channel)
  - Risk signals:
      1. Hub Centrality Anomaly   — payees collecting from many distinct accounts in a burst
      2. Velocity Surge           — account submits N+ cheques in T hours (structuring)
      3. Amount Clustering        — multiple cheques near round-number laundering thresholds
      4. Bipartite Conductance    — how tightly a payee cluster is coupled to one account group
      5. Community Isolate        — payee never seen before (cold-start risk)
      6. Reused MICR Route        — same routing code appears with different banks (MICR spoofing)

Each signal returns a 0-1 sub-score. A weighted linear combination is stored as
`cross_account_risk` in FraudAnalysis (field already in DB schema).

Graph is built on-the-fly from the live Cheque & FraudAnalysis tables using a
72-hour sliding temporal window — no separate graph database needed.

Research Justification:
  Graph neural / structural approaches to payment fraud outperform tabular ML alone
  (Akoglu et al. 2015; Weber et al. 2019 — EllipticDataset; Huang et al. 2022).
  This service implements the key topological signals without requiring a GNN
  training loop, making it suitable for a prototype with limited labelled data.
"""
from __future__ import annotations

import json
import math
import logging
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any

logger = logging.getLogger(__name__)

# ── optional networkx import ─────────────────────────────────────────────────
try:
    import networkx as nx
    _NX_AVAILABLE = True
except ImportError:
    _NX_AVAILABLE = False
    logger.warning("networkx not available – graph service will use lightweight fallback.")

# ── constants ─────────────────────────────────────────────────────────────────
TEMPORAL_WINDOW_HOURS: int = 72          # sliding window for edge inclusion
VELOCITY_THRESHOLD_N: int = 4           # >= N cheques from same account in window → flag
VELOCITY_THRESHOLD_HOURS: float = 24.0  # window for velocity check
HUB_DEGREE_THRESHOLD: int = 5          # payee node degree >= N → hub anomaly
ROUND_AMOUNT_TOLERANCES = [             # laundering-typical thresholds (INR)
    49_999, 99_999, 199_999, 499_999, 999_999
]
ROUND_AMOUNT_BAND = 2000               # ± band around each threshold counts as "near-round"

# Signal weights (sum to 1.0)
_WEIGHTS = {
    "hub_centrality":    0.25,
    "velocity_surge":    0.25,
    "amount_clustering": 0.15,
    "conductance":       0.15,
    "cold_start_payee":  0.10,
    "micr_spoof":        0.10,
}


# ─────────────────────────────────────────────────────────────────────────────
class GraphRiskService:
    """
    Builds a bipartite transaction graph from historical cheque records and
    computes a composite structural risk score for a newly presented cheque.

    Usage
    -----
        service = GraphRiskService()
        score, detail = service.compute_risk(
            account_number   = "SBI_001234",
            payee            = "Sunrise Traders",
            amount           = 99850.00,
            micr_code        = "110002001",
            cheque_id        = 42,
            db               = db_session
        )
        # score: float 0.0 – 100.0
        # detail: dict  (stored as JSON in forensic_details)
    """

    # ── public entry point ────────────────────────────────────────────────────
    def compute_risk(
        self,
        account_number: str,
        payee: str,
        amount: float,
        micr_code: Optional[str],
        cheque_id: int,
        db,
    ) -> Tuple[float, Dict[str, Any]]:
        """
        Returns (risk_score: 0–100, detail_dict).
        """
        try:
            edges = self._load_edges(db, exclude_cheque_id=cheque_id)
            if _NX_AVAILABLE:
                G = self._build_graph(edges)
                signals = self._compute_signals_nx(
                    G, edges, account_number, payee, amount, micr_code
                )
            else:
                signals = self._compute_signals_fallback(
                    edges, account_number, payee, amount, micr_code
                )

            composite = self._aggregate(signals)
            detail = {
                "engine": "networkx_graph" if _NX_AVAILABLE else "adjacency_fallback",
                "signals": signals,
                "composite_score": round(composite, 4),
                "graph_edges_in_window": len(edges),
                "temporal_window_hours": TEMPORAL_WINDOW_HOURS,
            }
            logger.info(
                f"[GraphRisk] cheque_id={cheque_id} account={account_number} "
                f"payee={payee[:20]} score={composite:.2f}"
            )
            return round(composite, 2), detail

        except Exception as exc:
            logger.error(f"[GraphRisk] compute_risk failed: {exc}", exc_info=True)
            return 0.0, {"engine": "error", "error": str(exc), "signals": {}}

    # ── graph construction ────────────────────────────────────────────────────
    def _load_edges(self, db, exclude_cheque_id: int) -> List[Dict]:
        """
        Load all cheque edges from the DB within the temporal window.
        Returns list of edge-dicts: {account, payee, amount, micr, ts, fraud_score}.
        """
        try:
            from ..models.cheque import Cheque as ChequeModel, FraudAnalysis as FraudAnalysisModel

            cutoff = datetime.utcnow() - timedelta(hours=TEMPORAL_WINDOW_HOURS)

            rows = (
                db.query(
                    ChequeModel.account_number,
                    ChequeModel.payee,
                    ChequeModel.amount_figures,
                    ChequeModel.micr_code,
                    ChequeModel.upload_date,
                    FraudAnalysisModel.fraud_score,
                )
                .outerjoin(
                    FraudAnalysisModel,
                    FraudAnalysisModel.cheque_id == ChequeModel.id,
                )
                .filter(
                    ChequeModel.id != exclude_cheque_id,
                    ChequeModel.upload_date >= cutoff,
                    ChequeModel.account_number.isnot(None),
                )
                .all()
            )

            edges = []
            for row in rows:
                edges.append({
                    "account": row.account_number or "UNKNOWN",
                    "payee":   (row.payee or "UNKNOWN").strip().upper(),
                    "amount":  row.amount_figures or 0.0,
                    "micr":    row.micr_code or "",
                    "ts":      row.upload_date or datetime.utcnow(),
                    "fraud_score": row.fraud_score or 0.0,
                })
            return edges

        except Exception as exc:
            logger.warning(f"[GraphRisk] _load_edges failed: {exc}")
            return []

    def _build_graph(self, edges: List[Dict]):
        """Build a bipartite NetworkX DiGraph: account → payee edges weighted by amount."""
        G = nx.DiGraph()
        for e in edges:
            acc  = f"ACC:{e['account']}"
            pay  = f"PAY:{e['payee']}"
            amt  = e["amount"]
            G.add_node(acc, node_type="account")
            G.add_node(pay, node_type="payee")
            if G.has_edge(acc, pay):
                G[acc][pay]["weight"] += amt
                G[acc][pay]["count"]  += 1
                G[acc][pay]["amounts"].append(amt)
            else:
                G.add_edge(acc, pay, weight=amt, count=1, amounts=[amt])
        return G

    # ── signal computations (networkx) ────────────────────────────────────────
    def _compute_signals_nx(
        self,
        G,
        edges: List[Dict],
        account: str,
        payee: str,
        amount: float,
        micr_code: Optional[str],
    ) -> Dict[str, float]:
        payee_node = f"PAY:{payee.strip().upper()}"
        acc_node   = f"ACC:{account}"

        return {
            "hub_centrality":    self._hub_centrality_signal(G, payee_node),
            "velocity_surge":    self._velocity_signal(edges, account),
            "amount_clustering": self._amount_clustering_signal(edges, payee, amount),
            "conductance":       self._conductance_signal(G, acc_node, payee_node),
            "cold_start_payee":  self._cold_start_signal(G, payee_node),
            "micr_spoof":        self._micr_spoof_signal(edges, micr_code),
        }

    def _hub_centrality_signal(self, G, payee_node: str) -> float:
        """
        Payee collecting from many distinct accounts within window → hub anomaly.
        Score scales with in-degree beyond threshold.
        """
        if payee_node not in G:
            return 0.0  # first-seen → handled by cold_start signal
        in_deg = G.in_degree(payee_node)
        if in_deg < HUB_DEGREE_THRESHOLD:
            return 0.0
        # Logistic scaling: 0 at threshold, ~0.8 at 3× threshold
        excess = in_deg - HUB_DEGREE_THRESHOLD
        return float(min(1.0, 1 - math.exp(-0.25 * excess)))

    def _conductance_signal(self, G, acc_node: str, payee_node: str) -> float:
        """
        Bipartite conductance: if this (account, payee) pair is strongly coupled
        (payee collects mostly from this one account) → suspicious concentration.
        """
        if payee_node not in G or acc_node not in G:
            return 0.0

        total_in = sum(d["count"] for _, _, d in G.in_edges(payee_node, data=True))
        if total_in == 0:
            return 0.0

        edge_count = G[acc_node][payee_node]["count"] if G.has_edge(acc_node, payee_node) else 0
        concentration = edge_count / total_in  # 1.0 = fully coupled (monopoly)

        # Suspicious only if payee has multiple sources (not just this account)
        if total_in < 2:
            return 0.0
        return float(min(1.0, concentration * 1.2))  # slight amplification

    # ── signal computations (no networkx dependency) ──────────────────────────
    def _velocity_signal(self, edges: List[Dict], account: str) -> float:
        """
        Structuring detection: ≥ N presentations from same account in 24 h.
        """
        cutoff = datetime.utcnow() - timedelta(hours=VELOCITY_THRESHOLD_HOURS)
        recent = [e for e in edges if e["account"] == account and e["ts"] >= cutoff]
        count = len(recent)
        if count < VELOCITY_THRESHOLD_N:
            return 0.0
        excess = count - VELOCITY_THRESHOLD_N
        return float(min(1.0, 0.5 + 0.1 * excess))

    def _amount_clustering_signal(
        self, edges: List[Dict], payee: str, new_amount: float
    ) -> float:
        """
        Detect round-number clustering (amounts near laundering thresholds).
        Aggregates both historical cheques to this payee AND the new amount.
        """
        payee_norm = payee.strip().upper()
        payee_amounts = [e["amount"] for e in edges if e["payee"] == payee_norm]
        payee_amounts.append(new_amount)

        near_threshold_count = 0
        for amt in payee_amounts:
            for threshold in ROUND_AMOUNT_TOLERANCES:
                if abs(amt - threshold) <= ROUND_AMOUNT_BAND:
                    near_threshold_count += 1
                    break  # one match per amount is enough

        ratio = near_threshold_count / len(payee_amounts) if payee_amounts else 0.0
        # Significant only if >= 30% of amounts cluster near thresholds
        if ratio < 0.30:
            return 0.0
        return float(min(1.0, ratio * 1.3))

    def _cold_start_signal(self, G, payee_node: str) -> float:
        """
        New payee never seen in graph → elevated prior risk (cold-start).
        Returns 0.5 (moderate) if brand-new, 0.0 if established.
        """
        if payee_node not in G:
            return 0.5  # unknown payee
        if G.in_degree(payee_node) == 0:
            return 0.3  # in graph but no incoming transactions yet
        return 0.0

    def _micr_spoof_signal(
        self, edges: List[Dict], micr_code: Optional[str]
    ) -> float:
        """
        MICR routing spoof: same MICR code seen with different bank_name / IFSC prefixes
        within the window (indicates forged MICR strip).
        We proxy with unique payees per MICR — too many distinct payees on one MICR
        routing code is atypical.
        """
        if not micr_code:
            return 0.0

        same_micr = [e for e in edges if e["micr"] == micr_code]
        if not same_micr:
            return 0.0

        distinct_payees = len({e["payee"] for e in same_micr})
        if distinct_payees <= 3:
            return 0.0
        # >3 payees per MICR routing code in 72 h is atypical
        return float(min(1.0, (distinct_payees - 3) * 0.15))

    # ── fallback (no networkx) ────────────────────────────────────────────────
    def _compute_signals_fallback(
        self,
        edges: List[Dict],
        account: str,
        payee: str,
        amount: float,
        micr_code: Optional[str],
    ) -> Dict[str, float]:
        """Adjacency-list based computation when networkx is unavailable."""
        payee_norm = payee.strip().upper()
        # Rebuild adjacency counts manually
        payee_accounts: Dict[str, set] = defaultdict(set)
        acc_payee_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

        for e in edges:
            payee_accounts[e["payee"]].add(e["account"])
            acc_payee_counts[e["account"]][e["payee"]] += 1

        # Hub centrality
        hub_degree = len(payee_accounts.get(payee_norm, set()))
        if hub_degree >= HUB_DEGREE_THRESHOLD:
            excess = hub_degree - HUB_DEGREE_THRESHOLD
            hub_score = float(min(1.0, 1 - math.exp(-0.25 * excess)))
        else:
            hub_score = 0.0

        # Conductance (concentration check)
        total_in = sum(acc_payee_counts[a].get(payee_norm, 0) for a in acc_payee_counts)
        own_edges = acc_payee_counts[account].get(payee_norm, 0)
        conductance = 0.0
        if total_in >= 2 and own_edges > 0:
            conductance = float(min(1.0, (own_edges / total_in) * 1.2))

        # Cold start
        cold_start = 0.0
        if payee_norm not in payee_accounts:
            cold_start = 0.5

        return {
            "hub_centrality":    hub_score,
            "velocity_surge":    self._velocity_signal(edges, account),
            "amount_clustering": self._amount_clustering_signal(edges, payee, amount),
            "conductance":       conductance,
            "cold_start_payee":  cold_start,
            "micr_spoof":        self._micr_spoof_signal(edges, micr_code),
        }

    # ── aggregation ───────────────────────────────────────────────────────────
    def _aggregate(self, signals: Dict[str, float]) -> float:
        """Weighted linear combination → 0–100 composite risk score."""
        raw = sum(_WEIGHTS.get(k, 0.0) * v for k, v in signals.items())
        return min(100.0, max(0.0, raw * 100.0))

    # ── utility: graph summary for API response ───────────────────────────────
    def get_graph_summary(self, db) -> Dict[str, Any]:
        """
        Returns high-level graph topology stats for the /graph-risk/summary endpoint.
        Useful for researchers to inspect the live risk graph.
        """
        try:
            edges = self._load_edges(db, exclude_cheque_id=-1)
            if not edges:
                return {"nodes": 0, "edges": 0, "accounts": 0, "payees": 0,
                        "window_hours": TEMPORAL_WINDOW_HOURS}

            accounts = {e["account"] for e in edges}
            payees   = {e["payee"]   for e in edges}

            # Top 5 hub payees by distinct account connections
            payee_accounts: Dict[str, set] = defaultdict(set)
            for e in edges:
                payee_accounts[e["payee"]].add(e["account"])

            top_hubs = sorted(
                ((p, len(accs)) for p, accs in payee_accounts.items()),
                key=lambda x: x[1], reverse=True
            )[:5]

            if _NX_AVAILABLE:
                G = self._build_graph(edges)
                density = nx.density(G)
            else:
                density = None

            return {
                "nodes": len(accounts) + len(payees),
                "accounts": len(accounts),
                "payees": len(payees),
                "edges": len(edges),
                "graph_density": density,
                "top_hub_payees": [{"payee": p, "distinct_accounts": c} for p, c in top_hubs],
                "window_hours": TEMPORAL_WINDOW_HOURS,
                "engine": "networkx" if _NX_AVAILABLE else "fallback",
            }
        except Exception as exc:
            logger.error(f"[GraphRisk] get_graph_summary failed: {exc}")
            return {"error": str(exc)}
