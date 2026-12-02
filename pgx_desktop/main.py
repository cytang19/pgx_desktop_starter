import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from pgx_desktop.ui.main_window import MainWindow

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("PGx Desktop")
    app.setOrganizationName("PGx Laboratory")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
