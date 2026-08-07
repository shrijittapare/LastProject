# LP

## 📅 Timeline Roadmap

### **Phase 1: Foundation (Week 1–2)**
- Collect cheque image dataset (genuine + fraudulent samples).
- Preprocess images (grayscale, denoising, cropping text/signature regions).
- Set up project structure and environment (Python, OpenCV, scikit-learn, PyTorch/TensorFlow).

---

### **Phase 2: OCR & Text Features (Week 3–4)**
- Implement OCR (Tesseract or transformer-based OCR).
- Extract structured fields (payee, amount, date, account number).
- Encode text features (numeric + categorical).
- Validate OCR accuracy with sample cheques.

---

### **Phase 3: Signature Verification (Week 5–6)**
- Train Siamese CNN or Deep CNN for signature similarity.
- Generate embeddings and similarity scores.
- Test with genuine vs forged signatures.
- Evaluate using confusion matrix and ROC curve.

---

### **Phase 4: Fraud Classification (Week 7–8)**
- Combine vectors: OCR text features + signature scores + image tampering indicators.
- Train classifiers (Random Forest, SVM, Deep Learning ensemble).
- Handle class imbalance with SMOTE or weighted loss.
- Evaluate with precision, recall, F1-score, PR curve.

---

### **Phase 5: Explainability (Week 9)**
- Integrate **Grad-CAM** for CNN transparency (highlight suspicious cheque regions).
- Apply **LIME** for fraud classifier explanations.
- Generate interpretable outputs for auditors/bank staff.

---

### **Phase 6: Deployment Prototype (Week 10–11)**
- Wrap models into REST API (Flask/FastAPI).
- Integrate with cheque scanner hardware (printer-sized prototype).
- Optional: Blockchain logging for tamper-proof records.

---

### **Phase 7: Integration & Scaling (Week 12+)**
- Connect with customer database (account details, transaction history).
- Add hybrid fraud detection (structured + unstructured data).
- Monitor performance in real-world deployment.
- Retrain periodically to handle new fraud patterns (concept drift).
