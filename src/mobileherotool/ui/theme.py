"""Theme management (Dark Navy & Blue and Light themes) for MobileHeroTool."""

from __future__ import annotations

from typing import Literal

ThemeName = Literal["dark", "light"]

DARK_QSS = """
QMainWindow, QWidget#RootContainer {
    background-color: #0B1220;
    color: #E2E8F0;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}
QFrame#HeaderBar {
    background-color: #0F172A;
    border-bottom: 1px solid #1E293B;
}
QLabel#AppTitle {
    color: #F8FAFC;
    font-size: 16px;
    font-weight: 700;
}
QLabel#ConnectionBadge {
    background-color: #162238;
    color: #93C5FD;
    border: 1px solid #1D4ED8;
    border-radius: 10px;
    padding: 4px 10px;
    font-weight: 600;
}
QComboBox#DeviceSelector {
    background-color: #162238;
    color: #E2E8F0;
    border: 1px solid #253654;
    border-radius: 6px;
    padding: 5px 10px;
    min-width: 220px;
}
QComboBox#DeviceSelector::drop-down {
    border: none;
    width: 22px;
}
QPushButton {
    background-color: #1D4ED8;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #2563EB;
}
QPushButton:pressed {
    background-color: #1E40AF;
}
QPushButton:disabled {
    background-color: #1E293B;
    color: #64748B;
}
QPushButton[secondary="true"] {
    background-color: #162238;
    color: #CBD5E1;
    border: 1px solid #253654;
}
QPushButton[secondary="true"]:hover {
    background-color: #1E2F4D;
    color: #FFFFFF;
}
QListWidget#SidebarList {
    background-color: #0F172A;
    border-right: 1px solid #1E293B;
    outline: none;
    padding: 8px 6px;
}
QListWidget#SidebarList::item {
    color: #CBD5E1;
    padding: 9px 12px;
    margin: 2px 4px;
    border-radius: 6px;
    font-weight: 500;
}
QListWidget#SidebarList::item:hover {
    background-color: #162238;
    color: #FFFFFF;
}
QListWidget#SidebarList::item:selected {
    background-color: #1D4ED8;
    color: #FFFFFF;
    font-weight: 600;
}
QScrollArea#WorkspaceScroll, QWidget#WorkspaceContent {
    background-color: #0B1220;
    border: none;
}
QFrame#StatusCard {
    background-color: #111B2E;
    border: 1px solid #1E2F4D;
    border-radius: 10px;
}
QFrame#StatusCard:hover {
    border-color: #3B82F6;
}
QLabel#CardTitle {
    color: #F8FAFC;
    font-size: 14px;
    font-weight: 600;
}
QLabel#CardSubtitle, QLabel#SectionSubtitle {
    color: #94A3B8;
}
QLabel#SectionTitle {
    color: #F8FAFC;
    font-size: 20px;
    font-weight: 700;
}
QLabel#StatusPill {
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#StatusPill[status="IMPLEMENTED"] {
    background-color: #064E3B;
    color: #6EE7B7;
    border: 1px solid #059669;
}
QLabel#StatusPill[status="EXPERIMENTAL"] {
    background-color: #78350F;
    color: #FCD34D;
    border: 1px solid #D97706;
}
QLabel#StatusPill[status="NOT_AVAILABLE"], QLabel#StatusPill[status="UNSUPPORTED"] {
    background-color: #1E293B;
    color: #94A3B8;
    border: 1px solid #334155;
}
QFrame#NotificationBar {
    background-color: #13223D;
    border: 1px solid #1D4ED8;
    border-radius: 8px;
}
QFrame#ConsoleContainer {
    background-color: #090F1A;
    border-top: 1px solid #1E293B;
}
QPlainTextEdit#OperationConsole {
    background-color: #090F1A;
    color: #CBD5E1;
    border: none;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 12px;
}
QTableWidget {
    background-color: #111B2E;
    color: #E2E8F0;
    gridline-color: #1E2F4D;
    border: 1px solid #1E2F4D;
    border-radius: 8px;
}
QHeaderView::section {
    background-color: #162238;
    color: #93C5FD;
    padding: 6px;
    border: none;
    border-bottom: 1px solid #1E2F4D;
    font-weight: 600;
}
QComboBox, QLineEdit {
    background-color: #162238;
    color: #E2E8F0;
    border: 1px solid #253654;
    border-radius: 6px;
    padding: 5px 8px;
}
QStatusBar {
    background-color: #0F172A;
    color: #94A3B8;
    border-top: 1px solid #1E293B;
}
"""

LIGHT_QSS = """
QMainWindow, QWidget#RootContainer {
    background-color: #F1F5F9;
    color: #0F172A;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}
QFrame#HeaderBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #CBD5E1;
}
QLabel#AppTitle {
    color: #0F172A;
    font-size: 16px;
    font-weight: 700;
}
QLabel#ConnectionBadge {
    background-color: #EFF6FF;
    color: #1D4ED8;
    border: 1px solid #93C5FD;
    border-radius: 10px;
    padding: 4px 10px;
    font-weight: 600;
}
QComboBox#DeviceSelector {
    background-color: #F8FAFC;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 5px 10px;
    min-width: 220px;
}
QPushButton {
    background-color: #1D4ED8;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #2563EB;
}
QPushButton:disabled {
    background-color: #E2E8F0;
    color: #94A3B8;
}
QPushButton[secondary="true"] {
    background-color: #FFFFFF;
    color: #334155;
    border: 1px solid #CBD5E1;
}
QPushButton[secondary="true"]:hover {
    background-color: #F8FAFC;
    color: #0F172A;
}
QListWidget#SidebarList {
    background-color: #0F172A;
    border-right: 1px solid #1E293B;
    outline: none;
    padding: 8px 6px;
}
QListWidget#SidebarList::item {
    color: #CBD5E1;
    padding: 9px 12px;
    margin: 2px 4px;
    border-radius: 6px;
    font-weight: 500;
}
QListWidget#SidebarList::item:hover {
    background-color: #1E293B;
    color: #FFFFFF;
}
QListWidget#SidebarList::item:selected {
    background-color: #2563EB;
    color: #FFFFFF;
    font-weight: 600;
}
QScrollArea#WorkspaceScroll, QWidget#WorkspaceContent {
    background-color: #F1F5F9;
    border: none;
}
QFrame#StatusCard {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
}
QFrame#StatusCard:hover {
    border-color: #2563EB;
}
QLabel#CardTitle {
    color: #0F172A;
    font-size: 14px;
    font-weight: 600;
}
QLabel#CardSubtitle, QLabel#SectionSubtitle {
    color: #475569;
}
QLabel#SectionTitle {
    color: #0F172A;
    font-size: 20px;
    font-weight: 700;
}
QLabel#StatusPill {
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#StatusPill[status="IMPLEMENTED"] {
    background-color: #D1FAE5;
    color: #065F46;
    border: 1px solid #10B981;
}
QLabel#StatusPill[status="EXPERIMENTAL"] {
    background-color: #FEF3C7;
    color: #92400E;
    border: 1px solid #F59E0B;
}
QLabel#StatusPill[status="NOT_AVAILABLE"], QLabel#StatusPill[status="UNSUPPORTED"] {
    background-color: #E2E8F0;
    color: #475569;
    border: 1px solid #CBD5E1;
}
QFrame#NotificationBar {
    background-color: #EFF6FF;
    border: 1px solid #93C5FD;
    border-radius: 8px;
}
QFrame#ConsoleContainer {
    background-color: #FFFFFF;
    border-top: 1px solid #CBD5E1;
}
QPlainTextEdit#OperationConsole {
    background-color: #F8FAFC;
    color: #0F172A;
    border: none;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 12px;
}
QTableWidget {
    background-color: #FFFFFF;
    color: #0F172A;
    gridline-color: #E2E8F0;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
}
QHeaderView::section {
    background-color: #F8FAFC;
    color: #1E3A8A;
    padding: 6px;
    border: none;
    border-bottom: 1px solid #CBD5E1;
    font-weight: 600;
}
QComboBox, QLineEdit {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 5px 8px;
}
QStatusBar {
    background-color: #FFFFFF;
    color: #475569;
    border-top: 1px solid #CBD5E1;
}
"""


def get_stylesheet(theme: ThemeName) -> str:
    """Return the QSS stylesheet for the requested theme ('dark' or 'light')."""
    return DARK_QSS if theme == "dark" else LIGHT_QSS
