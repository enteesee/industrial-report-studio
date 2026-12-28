import QtQuick

// Custom 2026 Toggle Switch (mượt, hiện đại, hỗ trợ focus ring & disabled WCAG AA)
Item {
    id: root
    property bool checked: false
    signal toggled(bool value)

    activeFocusOnTab: root.enabled
    implicitWidth: 34
    implicitHeight: 20

    Rectangle {
        anchors.fill: parent
        anchors.margins: -2
        radius: height / 2
        color: "transparent"
        border.width: root.activeFocus ? 2 : 0
        border.color: studio.palette.focusRing
    }

    Rectangle {
        id: track
        anchors.fill: parent
        radius: height / 2
        color: !root.enabled
               ? studio.palette.disabledBg
               : (root.checked ? studio.palette.accent : studio.palette.surfaceHover)
        border.width: 1
        border.color: !root.enabled
                      ? studio.palette.disabledBorder
                      : (root.checked ? studio.palette.accent : studio.palette.borderStrong)

        Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }
        Behavior on border.color { ColorAnimation { duration: DesignTokens.animFast } }

        Rectangle {
            width: parent.height - 6
            height: width
            radius: width / 2
            y: 3
            x: root.checked ? (parent.width - width - 3) : 3
            color: !root.enabled
                   ? studio.palette.disabledText
                   : (root.checked ? studio.palette.accentText : studio.palette.textSecondary)

            Behavior on x { NumberAnimation { duration: DesignTokens.animFast; easing.type: Easing.OutCubic } }
            Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }
        }
    }

    MouseArea {
        anchors.fill: parent
        cursorShape: root.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: if (root.enabled) {
            root.checked = !root.checked
            root.toggled(root.checked)
        }
    }
}
