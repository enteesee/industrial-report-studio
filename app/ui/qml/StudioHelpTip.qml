import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Nút trợ giúp (?) đơn sắc siêu gọn: hover hiện ToolTip ngắn, bấm mở Popup đọc hướng dẫn chi tiết (WCAG AA sáng/tối)
Item {
    id: root
    property string text: ""
    property string title: ""
    property int iconSize: 13
    property int popupWidth: 280

    implicitWidth: 20
    implicitHeight: 20
    width: implicitWidth
    height: implicitHeight

    Rectangle {
        anchors.fill: parent
        radius: 10
        color: (ma.containsMouse || helpPopup.visible) ? studio.palette.surfaceHover : "transparent"
        border.width: (ma.containsMouse || helpPopup.visible) ? 1 : 0
        border.color: studio.palette.border
        Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

        IconGlyph {
            anchors.centerIn: parent
            name: "help"
            width: root.iconSize
            height: root.iconSize
            strokeColor: (ma.containsMouse || helpPopup.visible) ? studio.palette.text : studio.palette.textMuted
            strokeWidth: 1.75
        }
    }

    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: {
            if (helpPopup.visible) helpPopup.close()
            else helpPopup.open()
        }
    }

    ToolTip {
        visible: root.text.length > 0 && ma.containsMouse && !helpPopup.visible
        delay: 280
        timeout: 6500
        x: Math.min(0, -root.popupWidth + 24)
        contentItem: Text {
            text: root.title.length > 0 ? (root.title + "\n" + root.text) : root.text
            color: studio.palette.text
            font.family: studio.sansFont
            font.pixelSize: 11
            wrapMode: Text.Wrap
            width: Math.min(root.popupWidth, implicitWidth)
            lineHeight: 1.3
        }
        background: Rectangle {
            radius: DesignTokens.rMd
            color: studio.palette.surfaceRaised
            border.width: 1
            border.color: studio.palette.borderStrong
        }
    }

    Popup {
        id: helpPopup
        padding: 10
        width: root.popupWidth
        y: root.height + 6
        x: Math.min(0, root.width - width)
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent

        background: Rectangle {
            radius: DesignTokens.rMd
            color: studio.palette.surfaceRaised
            border.width: 1
            border.color: studio.palette.borderStrong
        }

        contentItem: ColumnLayout {
            spacing: 4
            Text {
                visible: root.title.length > 0
                Layout.fillWidth: true
                text: root.title
                color: studio.palette.text
                font.family: studio.sansFont
                font.pixelSize: 11
                font.weight: Font.DemiBold
                wrapMode: Text.Wrap
            }
            Text {
                Layout.fillWidth: true
                text: root.text
                color: studio.palette.textSecondary
                font.family: studio.sansFont
                font.pixelSize: 11
                wrapMode: Text.Wrap
                lineHeight: 1.32
            }
        }
    }
}
