import cv2
from paddleocr import PaddleOCR
import sys

def get_image_dimensions(image_path):
    """
    Helper function to get and print image dimensions
    Returns (height, width) of the image
    """
    img = cv2.imread(image_path)
    if img is None:
        print(f"Error: Cannot read image at {image_path}")
        return None, None
    
    height, width = img.shape[:2]
    print(f"Image Dimensions:")
    print(f"  Height (y-axis): {height} pixels")
    print(f"  Width (x-axis): {width} pixels")
    print(f"  Coordinate system: (0,0) is top-left corner")
    print(f"  ymin: 0 to {height}, ymax: 0 to {height}")
    print(f"  xmin: 0 to {width}, xmax: 0 to {width}")
    
    return height, width

def extract_text_from_region(image_path, ymin, ymax, xmin, xmax):
    """
    Extract text from a specific region of an image using PaddleOCR
    
    Args:
        image_path: Path to the input image
        ymin: Top y-coordinate of the bounding box
        ymax: Bottom y-coordinate of the bounding box
        xmin: Left x-coordinate of the bounding box
        xmax: Right x-coordinate of the bounding box
    
    Returns:
        Extracted text string
    """
    # Load the image
    img = cv2.imread(image_path)
    if img is None:
        print(f"Error: Cannot read image at {image_path}")
        return None
    
    # Validate coordinates
    height, width = img.shape[:2]
    if ymin < 0 or ymax > height or xmin < 0 or xmax > width:
        print(f"Error: Coordinates out of bounds")
        print(f"  Valid range: ymin: 0-{height}, ymax: 0-{height}, xmin: 0-{width}, xmax: 0-{width}")
        return None
    
    if ymin >= ymax or xmin >= xmax:
        print(f"Error: Invalid coordinates (ymin must be < ymax, xmin must be < xmax)")
        return None
    
    # Crop the image to the specified region
    cropped = img[ymin:ymax, xmin:xmax]
    
    # Initialize PaddleOCR with English language support
    ocr = PaddleOCR(use_angle_cls=True, lang='en', show_log=False)
    
    # Run OCR on the cropped region
    result = ocr.ocr(cropped, cls=True)
    
    # Extract and clean the text
    if not result or not result[0]:
        print("No text detected in the specified region")
        return ""
    
    # Combine all detected text segments
    text_parts = []
    for line in result[0]:
        text_info = line[1]
        text = text_info[0]
        text_parts.append(text)
    
    extracted_text = " ".join(text_parts)
    return extracted_text

def main():
    if len(sys.argv) < 2:
        print("Usage: python targeted_ocr.py <image_path> [ymin] [ymax] [xmin] [xmax]")
        print("\nExample:")
        print("  python targeted_ocr.py sample.jpg 100 200 50 300")
        print("\nFirst, run with just the image path to see dimensions:")
        print("  python targeted_ocr.py sample.jpg")
        sys.exit(1)
    
    image_path = sys.argv[1]
    
    # If only image path is provided, just show dimensions
    if len(sys.argv) == 2:
        get_image_dimensions(image_path)
        sys.exit(0)
    
    # If coordinates are provided, extract text
    if len(sys.argv) < 6:
        print("Usage: python targeted_ocr.py <image_path> <ymin> <ymax> <xmin> <xmax>")
        print("\nExample:")
        print("  python targeted_ocr.py sample.jpg 100 200 50 300")
        sys.exit(1)
    
    # Parse coordinates
    try:
        ymin = int(sys.argv[2])
        ymax = int(sys.argv[3])
        xmin = int(sys.argv[4])
        xmax = int(sys.argv[5])
    except ValueError:
        print("Error: Coordinates must be integers")
        sys.exit(1)
    
    print(f"\nExtracting text from region:")
    print(f"  Image: {image_path}")
    print(f"  Region: ymin={ymin}, ymax={ymax}, xmin={xmin}, xmax={xmax}")
    print(f"  Crop size: {ymax-ymin} x {xmax-xmin} pixels")
    print()
    
    # Extract text
    extracted_text = extract_text_from_region(image_path, ymin, ymax, xmin, xmax)
    
    if extracted_text is not None:
        print("Extracted Text:")
        print(extracted_text)

if __name__ == "__main__":
    main()
