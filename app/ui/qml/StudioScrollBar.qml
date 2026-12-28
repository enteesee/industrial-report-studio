import QtQuick
import QtQuick.Controls

// Thanh cuộn mảnh 5px tự ẩn chuẩn desktop 2026
ScrollBar {
    id: bar
    policy: ScrollBar.AsNeeded
    implicitWidth: 6
    implicitHeight: 6
    hoverEnabled: true

    contentItem: Rectangle {
        implicitWidth: 5
        implicitHeight: 32
        radius: 2.5
        color: bar.pressed ? studio.palette.accent : (bar.hovered ? studio.palette.borderStrong : studio.palette.border)
        opacity: (bar.active || bar.hovered || bar.pressed) ? 0.85 : 0.0
        Behavior on opacity { NumberAnimation { duration: DesignTokens.animNormal } }
        Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }
    }

    background: Item {}
}
