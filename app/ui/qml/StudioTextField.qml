import QtQuick
import QtQuick.Controls

// Custom 2026 TextField với focus ring tinh tế & font Inter/Mono
Item {
    id: root
    property alias text: input.text
    property alias placeholderText: input.placeholderText
    property alias echoMode: input.echoMode
    property alias inputFocused: input.activeFocus
    property bool monospace: false
    property int fontSize: 12
    signal editingFinished()
    signal accepted()

    implicitHeight: 34
    implicitWidth: 200

    // Soft focus halo
    Rectangle {
        anchors.fill: parent
        anchors.margins: -2
        radius: DesignTokens.rMd + 2
        color: "transparent"
        border.width: input.activeFocus ? 2 : 0
        border.color: DesignTokens.withAlpha(studio.palette.accent, 0.28)
        Behavior on border.width { NumberAnimation { duration: DesignTokens.animFast } }
    }

    Rectangle {
        anchors.fill: parent
        radius: DesignTokens.rMd
        color: studio.palette.surfaceAlt
        border.width: 1
        border.color: input.activeFocus ? studio.palette.accent : (hoverHandler.hovered ? studio.palette.borderStrong : studio.palette.border)
        Behavior on border.color { ColorAnimation { duration: DesignTokens.animFast } }

        HoverHandler { id: hoverHandler }

        TextField {
            id: input
            anchors.fill: parent
            leftPadding: 10
            rightPadding: 10
            color: studio.palette.text
            placeholderTextColor: studio.palette.textMuted
            selectionColor: DesignTokens.withAlpha(studio.palette.accent, 0.32)
            selectedTextColor: studio.palette.text
            font.family: root.monospace ? studio.monoFont : studio.sansFont
            font.pixelSize: root.fontSize
            verticalAlignment: TextInput.AlignVCenter
            background: Item {}
            onEditingFinished: root.editingFinished()
            onAccepted: root.accepted()
        }
    }
}
