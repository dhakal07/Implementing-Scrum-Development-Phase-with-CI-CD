from PyQt6.QtWidgets import QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout
from PyQt6.QtGui import QPixmap, QImage
from PyQt6.QtCore import QTimer, Qt
import cv2
import sys

class RemoteCarGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Remote Car Control")
        self.setGeometry(100, 100, 800, 600)

        # Initial values for speed and camera
        self.speed = 0
        self.camera_on = True


        # Applied dark modern style to the whole window
        self.setStyleSheet("""
            QWidget {
                background-color: #1e1e1e;
                color: white;
                font-family: 'Segoe UI', sans-serif;
            }
            QLabel {
                font-size: 14px;
            }
        """)

        #TOP STATUS INFO
        self.top_info = QLabel("Speed: 0 | Camera: ON | Connection: OK", self)
        self.top_info.setStyleSheet("background-color: #004d99; color: white; padding: 8px; font-weight: bold;")
        self.top_info.setAlignment(Qt.AlignmentFlag.AlignCenter)

        #VIDEO DISPLAY
        self.video_label = QLabel(self)
        self.video_label.setFixedSize(640, 360)

        #INFO LABEL
        self.info_label = QLabel("Info: Ready", self)
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        #BUTTONS STYLES
        button_style = """
            QPushButton {
                background-color: #007acc;
                color: white;
                font-size: 17px;
                padding: 10px;
                border-radius: 8px;
            }
            QPushButton:hover {
                background-color: #005f99;
            }
        """

        self.btn_forward = QPushButton("\u25B2 Forward")
        self.btn_left = QPushButton("\u25C4 Left")
        self.btn_stop = QPushButton("\u25A0 Stop")
        self.btn_right = QPushButton("\u25BA Right")
        self.btn_backward = QPushButton("\u25BC Backward")
        self.btn_toggle_camera = QPushButton("Toggle Camera")

        for btn in [self.btn_forward, self.btn_left, self.btn_stop, self.btn_right, self.btn_backward, self.btn_toggle_camera]:
            btn.setStyleSheet(button_style)

        #CONTROL BUTTON LAYOUT
        control_layout = QVBoxLayout()
        row1 = QHBoxLayout()
        row2 = QHBoxLayout()
        row3 = QHBoxLayout()

        row1.addWidget(self.btn_forward, alignment=Qt.AlignmentFlag.AlignCenter)
        row2.addWidget(self.btn_left, alignment=Qt.AlignmentFlag.AlignCenter)
        row2.addWidget(self.btn_stop, alignment=Qt.AlignmentFlag.AlignCenter)
        row2.addWidget(self.btn_right, alignment=Qt.AlignmentFlag.AlignCenter)
        row3.addWidget(self.btn_backward, alignment=Qt.AlignmentFlag.AlignCenter)

        control_layout.addLayout(row1)
        control_layout.addLayout(row2)
        control_layout.addLayout(row3)

        #STATUS LABEL
        self.status_label = QLabel("Status: Connected", self)
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        #MAIN LAYOUT
        main_layout = QVBoxLayout()
        main_layout.addWidget(self.top_info)
        main_layout.addWidget(self.video_label)
        main_layout.addWidget(self.info_label)
        main_layout.addLayout(control_layout)
        main_layout.addWidget(self.btn_toggle_camera)
        main_layout.addWidget(self.status_label)
        self.setLayout(main_layout)

        #VIDEO CAPTURE SETUP ---------------------- #
        self.video_source = 0  # Here Stream URL Can be Changed if needed
        self.cap = cv2.VideoCapture(self.video_source)

        # Timer to update video every 10ms
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_video)
        self.timer.start(10)

        # Button Events
        self.btn_forward.clicked.connect(self.move_forward)
        self.btn_left.clicked.connect(self.move_left)
        self.btn_stop.clicked.connect(self.stop_car)
        self.btn_right.clicked.connect(self.move_right)
        self.btn_backward.clicked.connect(self.move_backward)
        self.btn_toggle_camera.clicked.connect(self.toggle_camera)

    def update_video(self):
        if self.camera_on and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                h, w, ch = frame.shape
                bytes_per_line = ch * w
                q_img = QImage(frame.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
                pixmap = QPixmap.fromImage(q_img)
                self.video_label.setPixmap(pixmap)

    def move_forward(self):
        self.speed = min(100, self.speed + 10)
        self.info_label.setText("Info: Moving Forward")
        self.update_top_info()
        print("Moving Forward")

    def move_left(self):
        self.info_label.setText("Info: Turning Left")
        self.update_top_info()
        print("Turning Left")

    def move_right(self):
        self.info_label.setText("Info: Turning Right")
        self.update_top_info()
        print("Turning Right")

    def move_backward(self):
        self.speed = min(100, self.speed + 10)
        self.info_label.setText("Info: Moving Backward")
        self.update_top_info()
        print("Moving Backward")

    def stop_car(self):
        self.speed = 0
        self.info_label.setText("Info: Stopping")
        self.update_top_info()
        print("Stopping")

    def toggle_camera(self):
        self.camera_on = not self.camera_on
        if self.camera_on:
            self.cap.open(self.video_source)
            self.timer.start(10)
            self.info_label.setText("Info: Camera Turned ON")
        else:
            self.timer.stop()
            self.cap.release()
            self.video_label.clear()
            self.info_label.setText("Info: Camera Turned OFF")
        self.update_top_info()

    def update_top_info(self):
        camera_status = "ON" if self.camera_on else "OFF"
        self.top_info.setText(f"Speed: {self.speed} | Camera: {camera_status} | Connection: OK")

    def closeEvent(self, event):
        if self.cap.isOpened():
            self.cap.release()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = RemoteCarGUI()
    window.show()
    sys.exit(app.exec())
