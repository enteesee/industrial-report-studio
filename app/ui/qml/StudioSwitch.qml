import QtQuick

// Custom 2026 Toggle Switch (mượt, hiện đại, thay CheckBox Qt cổ điển)
Item {
    id: root
    property bool checked: false
    signal toggled(bool value)

    implicitWidth: 34
    implicitHeight: 20

    Rectangle {
        id: track
        anchors.fill: parent
        radius: height / 2
        color: root.checked ? studio.palette.accent : studio.palette.surfaceHover
        border.width: 1
        border.color: root.checked ? studio.palette.accent : studio.palette.borderStrong

        Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }
        Behavior on border.color { ColorAnimation { duration: DesignTokens.animFast } }

        Rectangle {
            width: parent.height - 6
            height: width
            radius: width / 2
            y: 3
            x: root.checked ? (parent.width - width - 3) : 3
            color: root.checked ? studio.palette.accentText : studio.palette.textMuted

            Behavior on x { NumberAnimation { duration: DesignTokens.animFast; easing.type: Easing.OutCubic } }
            Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }
        }
    }

    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: {
            root.checked = !root.checked
            root.toggled(root.checked)
        }
    }
}
