import os
import cv2
import numpy as np
from ultralytics import YOLO
from pyzbar import pyzbar
try:
    import pandas as pd
except ImportError:
    print("Warning: pandas not installed. Some features may not work.")


class GasMeterDetector:
    def __init__(self):
        self.model = None
        self.model_path = None

    def load_model(self, model_path):
        self.model_path = model_path
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"Model file not found: '{self.model_path}'")
        try:
            print(f"Loading model: {self.model_path}")
            self.model = YOLO(self.model_path)
            print("Model loaded successfully!")
        except Exception as e:
            raise RuntimeError(f"Failed to load model: {e}")

    def draw_text_with_background(self, image, text, position, font_scale=1.5,
                                  text_color=(255, 255, 255), thickness=2):
        font = cv2.FONT_HERSHEY_SIMPLEX
        text_size, _ = cv2.getTextSize(text, font, font_scale, thickness)
        text_w, text_h = text_size

        bg_x, bg_y = position[0], position[1] - text_h - 10
        bg_w, bg_h = text_w + 10, text_h + 10
        bg_y = max(0, bg_y)

        sub_img = image[bg_y:bg_y + bg_h, bg_x:bg_x + bg_w]
        black_rect = np.zeros(sub_img.shape, dtype=np.uint8)
        res = cv2.addWeighted(sub_img, 0.5, black_rect, 0.5, 1.0)
        image[bg_y:bg_y + bg_h, bg_x:bg_x + bg_w] = res

        cv2.putText(image, text, (position[0] + 5, position[1] - 5),
                    font, font_scale, text_color, thickness)
        return image

    def get_adaptive_text_params(self, image_width):
        if image_width < 800:
            font_scale, thickness = 1.0, 2
        elif image_width < 1200:
            font_scale, thickness = 1.5, 2
        elif image_width < 1600:
            font_scale, thickness = 2.0, 3
        else:
            font_scale, thickness = 2.5, 3
        return font_scale, thickness

    def _run_detection(self, image):
        return self.model.predict(source=image, save=False, conf=0.1,
                                  iou=0.5, agnostic_nms=True, verbose=False)

    def _extract_info_from_results(self, results, original_image):
        result = results[0]
        detected_digits = []
        detected_barcode_roi = None

        for box in result.boxes:
            class_id = int(box.cls[0])
            class_name = self.model.names[class_id]

            if class_name == 'barcode':
                xyxy = box.xyxy[0].cpu().numpy().astype(int)
                x1, y1, x2, y2 = xyxy
                detected_barcode_roi = original_image[y1:y2, x1:x2]
            else:  # 数字
                center_x = float(box.xywh[0][0])
                detected_digits.append((center_x, class_name))

        if len(detected_digits) == 5:
            detected_digits.sort(key=lambda x: x[0])
            meter_reading = "".join([digit for _, digit in detected_digits])
        else:
            meter_reading = f"Reading Error (Found {len(detected_digits)} of 5 digits)"

        barcode_data = "Not Found"
        if detected_barcode_roi is not None:
            try:
                gray_barcode = cv2.cvtColor(detected_barcode_roi, cv2.COLOR_BGR2GRAY)
                barcodes = pyzbar.decode(gray_barcode)
                if barcodes:
                    barcode_data = barcodes[0].data.decode('utf-8')
                else:
                    barcode_data = "Unreadable / Damaged"
            except Exception:
                barcode_data = "Decode Error"

        return {
            "meter_reading": meter_reading,
            "barcode_data": barcode_data,
            "raw_result": result
        }

    def process_single_image_for_annotation(self, image_path):
        original_image = cv2.imread(image_path)
        if original_image is None:
            print(f"    -> Warning: Cannot read image {os.path.basename(image_path)}")
            return None

        results = self._run_detection(original_image)
        info = self._extract_info_from_results(results, original_image)

        annotated_image = info["raw_result"].plot(line_width=2, font_size=5, conf=False)

        reading_text = f"Reading: {info['meter_reading']}"
        barcode_text = f"Barcode: {info['barcode_data']}"

        image_height, image_width = annotated_image.shape[:2]
        font_scale, thickness = self.get_adaptive_text_params(image_width)

        annotated_image = self.draw_text_with_background(
            annotated_image, reading_text, position=(30, 80),
            font_scale=font_scale, text_color=(50, 255, 50), thickness=thickness)
        annotated_image = self.draw_text_with_background(
            annotated_image, barcode_text,
            position=(30, 80 + int(font_scale * 50)),
            font_scale=font_scale, text_color=(255, 200, 100), thickness=thickness)

        return annotated_image

    def extract_data_for_excel(self, image_path):
        original_image = cv2.imread(image_path)
        if original_image is None:
            return None

        results = self._run_detection(original_image)
        info = self._extract_info_from_results(results, original_image)

        return {
            "meter_reading": info["meter_reading"],
            "barcode_data": info["barcode_data"],
            "image_path": image_path
        }