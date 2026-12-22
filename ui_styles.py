APP_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #090D16;
    color: #E2E8F0;
    font-family: "SF Pro Text", "Segoe UI", "Inter", "Ubuntu", "Noto Sans", sans-serif;
    font-size: 13px;
}

/* Sidebar */
QFrame#Sidebar {
    background-color: #0D1321;
    border-right: 1px solid #1E293B;
}

QLabel#LogoBadge {
    background-color: #4F46E5;
    color: #FFFFFF;
    font-weight: 800;
    font-size: 14px;
    border-radius: 10px;
    padding: 6px 10px;
}

QLabel#AppTitle {
    font-size: 17px;
    font-weight: 700;
    color: #F8FAFC;
    letter-spacing: 0.2px;
}

QLabel#AppSubtitle {
    font-size: 11px;
    color: #64748B;
}

QPushButton#NavButton {
    text-align: left;
    padding: 11px 14px;
    border-radius: 10px;
    border: 1px solid transparent;
    background-color: transparent;
    color: #94A3B8;
    font-size: 13px;
    font-weight: 500;
}

QPushButton#NavButton:hover {
    background-color: #161F33;
    color: #F8FAFC;
}

QPushButton#NavButton[active="true"] {
    background-color: #1E293B;
    border: 1px solid #334155;
    color: #FFFFFF;
    font-weight: 700;
}

/* Cards */
QFrame#Card {
    background-color: #111827;
    border: 1px solid #1F2937;
    border-radius: 14px;
}

QFrame#TaskCard {
    background-color: #111827;
    border: 1px solid #243044;
    border-radius: 16px;
}

QFrame#SummaryBanner {
    background-color: #111B33;
    border: 1px solid #2563EB;
    border-radius: 14px;
}

QFrame#ThinkingCard {
    background-color: #101829;
    border: 1px solid #3730A3;
    border-radius: 16px;
}

/* Markdown Code-Box Container */
QFrame#MarkdownBox {
    background-color: #0A0F1C;
    border: 1px solid #263248;
    border-radius: 11px;
}

QFrame#MarkdownBoxHeader {
    background-color: #151E31;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
    border-bottom: 1px solid #263248;
}

QLabel#MdLangTag {
    color: #94A3B8;
    font-family: "SF Mono", "Menlo", "Cascadia Code", "JetBrains Mono", "Consolas", monospace;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.6px;
}

QPlainTextEdit#MdRawView {
    background-color: #0A0F1C;
    color: #E2E8F0;
    border: none;
    border-bottom-left-radius: 10px;
    border-bottom-right-radius: 10px;
    padding: 12px 14px;
    font-family: "SF Mono", "Menlo", "Cascadia Code", "JetBrains Mono", "Consolas", monospace;
    font-size: 12.5px;
    selection-background-color: #4F46E5;
}

QTextBrowser#MdPreviewView {
    background-color: #0A0F1C;
    color: #E2E8F0;
    border: none;
    border-bottom-left-radius: 10px;
    border-bottom-right-radius: 10px;
    padding: 12px 14px;
    font-size: 13px;
    selection-background-color: #4F46E5;
}

/* Headings */
QLabel#SectionTitle {
    font-size: 20px;
    font-weight: 700;
    color: #F8FAFC;
}

QLabel#SectionHint {
    font-size: 12.5px;
    color: #94A3B8;
}

QLabel#FieldLabel {
    font-size: 12px;
    font-weight: 600;
    color: #CBD5E1;
}

/* Badges */
QLabel#StepBadge {
    background-color: #4F46E5;
    color: #FFFFFF;
    font-weight: 700;
    font-size: 11.5px;
    border-radius: 8px;
    padding: 4px 10px;
}

QLabel#ModelBadge {
    background-color: #064E3B;
    color: #6EE7B7;
    border: 1px solid #059669;
    font-weight: 700;
    font-size: 12px;
    border-radius: 8px;
    padding: 4px 10px;
}

QLabel#TierBadgeFast {
    background-color: #064E3B;
    color: #6EE7B7;
    border: 1px solid #047857;
    font-size: 11px;
    font-weight: 600;
    border-radius: 7px;
    padding: 2px 9px;
}

QLabel#TierBadgeBalanced {
    background-color: #1E3A8A;
    color: #93C5FD;
    border: 1px solid #2563EB;
    font-size: 11px;
    font-weight: 600;
    border-radius: 7px;
    padding: 2px 9px;
}

QLabel#TierBadgeFrontier {
    background-color: #4C1D95;
    color: #DDD6FE;
    border: 1px solid #7C3AED;
    font-size: 11px;
    font-weight: 600;
    border-radius: 7px;
    padding: 2px 9px;
}

QLabel#TierBadgeCoding {
    background-color: #164E63;
    color: #67E8F9;
    border: 1px solid #0891B2;
    font-size: 11px;
    font-weight: 600;
    border-radius: 7px;
    padding: 2px 9px;
}

QLabel#TierBadgeLocal {
    background-color: #3F3F46;
    color: #E4E4E7;
    border: 1px solid #52525B;
    font-size: 11px;
    font-weight: 600;
    border-radius: 7px;
    padding: 2px 9px;
}

/* Inputs */
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox {
    background-color: #090D16;
    color: #F8FAFC;
    border: 1px solid #263248;
    border-radius: 10px;
    padding: 9px 12px;
    selection-background-color: #4F46E5;
}

QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {
    border: 1px solid #6366F1;
}

QComboBox QAbstractItemView {
    background-color: #0D1321;
    color: #F8FAFC;
    border: 1px solid #334155;
    selection-background-color: #4F46E5;
}

QListWidget#ApiModelList {
    background-color: #090D16;
    color: #E2E8F0;
    border: 1px solid #263248;
    border-radius: 10px;
    padding: 5px;
    outline: none;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 12.5px;
}

QListWidget#ApiModelList::item {
    padding: 7px 10px;
    border-radius: 7px;
}

QListWidget#ApiModelList::item:hover {
    background-color: #161F33;
}

QListWidget#ApiModelList::item:selected {
    background-color: #4F46E5;
    color: #FFFFFF;
    font-weight: 700;
}

/* Buttons */
QPushButton#PrimaryButton {
    background-color: #4F46E5;
    color: #FFFFFF;
    border: none;
    border-radius: 10px;
    padding: 9px 18px;
    font-weight: 700;
    font-size: 13px;
}

QPushButton#PrimaryButton:hover {
    background-color: #4338CA;
}

QPushButton#PrimaryButton:disabled {
    background-color: #1F2937;
    color: #64748B;
}

QPushButton#SecondaryButton {
    background-color: #1E293B;
    color: #E2E8F0;
    border: 1px solid #334155;
    border-radius: 9px;
    padding: 7px 13px;
    font-weight: 600;
    font-size: 12.5px;
}

QPushButton#SecondaryButton:hover {
    background-color: #273549;
    color: #FFFFFF;
}

QPushButton#GhostButton {
    background-color: transparent;
    color: #94A3B8;
    border: 1px solid #263248;
    border-radius: 7px;
    padding: 4px 10px;
    font-size: 11.5px;
    font-weight: 600;
}

QPushButton#GhostButton:hover {
    background-color: #1E293B;
    color: #F8FAFC;
}

QPushButton#CopyButton {
    background-color: #059669;
    color: #FFFFFF;
    border: none;
    border-radius: 7px;
    padding: 4px 12px;
    font-size: 11.5px;
    font-weight: 700;
}

QPushButton#CopyButton:hover {
    background-color: #047857;
}

QPushButton#AccentButton {
    background-color: #0EA5E9;
    color: #082F49;
    border: none;
    border-radius: 9px;
    padding: 8px 14px;
    font-weight: 700;
    font-size: 12.5px;
}

QPushButton#AccentButton:hover {
    background-color: #38BDF8;
}

QPushButton#AccentButton:disabled {
    background-color: #1F2937;
    color: #64748B;
}

QPushButton#DangerButton {
    background-color: #450A0A;
    color: #FCA5A5;
    border: 1px solid #7F1D1D;
    border-radius: 8px;
    padding: 6px 12px;
    font-weight: 600;
    font-size: 12px;
}

QPushButton#DangerButton:hover {
    background-color: #7F1D1D;
    color: #FFFFFF;
}

/* ScrollArea & ScrollBars */
QScrollArea {
    border: none;
    background-color: transparent;
}

QScrollBar:vertical {
    background: transparent;
    width: 9px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: #263248;
    min-height: 28px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background: #3B4B6B;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

/* CheckBox */
QCheckBox {
    spacing: 8px;
    color: #E2E8F0;
}

QCheckBox::indicator {
    width: 17px;
    height: 17px;
    border-radius: 5px;
    border: 1px solid #475569;
    background-color: #090D16;
}

QCheckBox::indicator:checked {
    background-color: #4F46E5;
    border-color: #6366F1;
}
"""
