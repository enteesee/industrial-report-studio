import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Custom 2026 Chip / Tag (clickable hoặc badge tĩnh, hỗ trợ tooltipText khi hover)
Rectangle {
    id: root
    property string text: ""
    property string iconName: ""
    property string tooltipText: ""
    property bool active: false
    property bool clickable: false
    property bool monospace: false
    property string tone: "neutral" // neutral | accent | green | amber | red
    signal clicked()

    implicitHeight: 24
    implicitWidth: chipRow.implicitWidth + 16
    radius: DesignTokens.rSm

    color: {
        if (tone === "accent" || active) {
            return (clickable && chipMa.containsMouse) ? studio.palette.accentSoftHover : studio.palette.accentSoft
        }
        if (tone === "green") return studio.palette.ragGreenSoft
        if (tone === "amber") return studio.palette.ragAmberSoft
        if (tone === "red") return studio.palette.ragRedSoft
        return (clickable && chipMa.containsMouse) ? studio.palette.surfaceHover : studio.palette.surfaceAlt
    }
    border.width: 1
    border.color: {
        if (tone === "accent" || active) return studio.palette.selectedBorder
        if (tone === "green") return DesignTokens.withAlpha(studio.palette.ragGreen, 0.45)
        if (tone === "amber") return DesignTokens.withAlpha(studio.palette.ragAmber, 0.45)
        if (tone === "red") return DesignTokens.withAlpha(studio.palette.ragRed, 0.45)
        return (clickable && chipMa.containsMouse) ? studio.palette.borderStrong : studio.palette.border
    }

    Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

    RowLayout {
        id: chipRow
        anchors.centerIn: parent
        spacing: 5

        IconGlyph {
            visible: root.iconName.length > 0
            name: root.iconName
            width: 11
            height: 11
            strokeColor: chipTxt.color
        }

        Text {
            id: chipTxt
            text: root.text
            font.family: root.monospace ? studio.monoFont : studio.sansFont
            font.pixelSize: 10
            font.weight: (root.active || root.tone !== "neutral") ? Font.DemiBold : Font.Medium
            color: {
                if (root.tone === "accent" || root.active) return studio.palette.accentFg
                if (root.tone === "green") return studio.palette.ragGreen
                if (root.tone === "amber") return studio.palette.ragAmber
                if (root.tone === "red") return studio.palette.ragRed
                return studio.palette.textSecondary
            }
        }
    }

    MouseArea {
        id: chipMa
        anchors.fill: parent
        enabled: root.clickable || root.tooltipText.length > 0
        hoverEnabled: root.clickable || root.tooltipText.length > 0
        cursorShape: root.clickable ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: if (root.clickable) root.clicked()
    }

    ToolTip.visible: root.tooltipText.length > 0 && chipMa.containsMouse
    ToolTip.delay: 350
    ToolTip.text: root.tooltipText
}
