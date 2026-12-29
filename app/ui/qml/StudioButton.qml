import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Custom 2026 Button (primary | secondary | ghost | danger | accentSoft | success) — WCAG AA mọi trạng thái
Item {
    id: root
    property string text: ""
    property string iconName: ""
    property string variant: "secondary" // primary | secondary | ghost | danger | accentSoft | success
    property string tooltipText: ""
    property bool active: false
    property bool iconOnly: text.length === 0 && iconName.length > 0
    property int iconSize: 14
    property int fontSize: 12
    property int radius: DesignTokens.rMd
    property int horizontalPadding: iconOnly ? 0 : 12
    signal clicked()

    activeFocusOnTab: root.enabled
    implicitHeight: DesignTokens.hMd
    implicitWidth: iconOnly ? implicitHeight : Math.max(60, contentRow.implicitWidth + horizontalPadding * 2)

    Keys.onReturnPressed: if (root.enabled) root.clicked()
    Keys.onSpacePressed: if (root.enabled) root.clicked()

    property bool hovered: ma.containsMouse && root.enabled
    property bool pressed: ma.pressed && root.enabled

    property color bgColor: {
        if (!root.enabled) return variant === "ghost" ? "transparent" : studio.palette.disabledBg
        if (variant === "primary") {
            if (pressed) return studio.palette.accentPressed
            if (hovered) return studio.palette.accentHover
            return studio.palette.accent
        }
        if (variant === "danger") {
            if (pressed) return studio.palette.dangerPressed
            if (hovered) return studio.palette.dangerHover
            return studio.palette.dangerBg
        }
        if (variant === "success") {
            if (pressed) return studio.palette.successPressed
            if (hovered) return studio.palette.successHover
            return studio.palette.successBg
        }
        if (variant === "accentSoft" || active) {
            if (pressed) return studio.palette.accentSoftHover
            if (hovered) return studio.palette.selectedHoverBg
            return studio.palette.selectedBg
        }
        if (variant === "ghost") {
            if (pressed) return studio.palette.surfaceActive
            if (hovered) return studio.palette.surfaceHover
            return "transparent"
        }
        // secondary
        if (pressed) return studio.palette.surfaceActive
        if (hovered) return studio.palette.surfaceHover
        return studio.palette.surfaceRaised
    }

    property color borderColor: {
        if (!root.enabled) return variant === "ghost" ? "transparent" : studio.palette.disabledBorder
        if (variant === "primary" || variant === "danger" || variant === "success") return "transparent"
        if (variant === "accentSoft" || active) return studio.palette.selectedBorder
        if (variant === "ghost") return hovered ? studio.palette.border : "transparent"
        return hovered ? studio.palette.borderStrong : studio.palette.border
    }

    property color fgColor: {
        if (!root.enabled) return studio.palette.disabledText
        if (variant === "primary") return studio.palette.accentText
        if (variant === "danger") return studio.palette.dangerText
        if (variant === "success") return studio.palette.successText
        if (variant === "accentSoft" || active) return studio.palette.selectedAccent
        if (variant === "ghost") return hovered ? studio.palette.text : studio.palette.textSecondary
        return studio.palette.text
    }

    // Focus ring chuẩn WCAG 2.1 SC 1.4.11 (>= 3:1)
    Rectangle {
        anchors.fill: parent
        anchors.margins: -2
        radius: root.radius + 2
        color: "transparent"
        border.width: root.activeFocus ? 2 : 0
        border.color: studio.palette.focusRing
        Behavior on border.width { NumberAnimation { duration: DesignTokens.animFast } }
    }

    Rectangle {
        id: bg
        anchors.fill: parent
        radius: root.radius
        color: root.bgColor
        border.width: root.borderColor === "transparent" ? 0 : 1
        border.color: root.borderColor

        Behavior on color { ColorAnimation { duration: DesignTokens.animFast; easing.type: Easing.OutCubic } }
        Behavior on border.color { ColorAnimation { duration: DesignTokens.animFast } }

        // Subtle inner top sheen on primary & secondary buttons (Linear-style tactile feel)
        Rectangle {
            visible: root.enabled && (root.variant === "primary" || root.variant === "secondary")
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 1
            anchors.rightMargin: 1
            anchors.topMargin: 1
            height: 1
            radius: root.radius
            color: root.variant === "primary"
                   ? Qt.rgba(1, 1, 1, 0.24)
                   : (studio.uiTheme === "dark" ? Qt.rgba(1, 1, 1, 0.06) : Qt.rgba(1, 1, 1, 0.7))
        }
    }

    RowLayout {
        id: contentRow
        anchors.centerIn: parent
        spacing: 6

        IconGlyph {
            visible: root.iconName.length > 0
            name: root.iconName
            width: root.iconSize
            height: root.iconSize
            strokeColor: root.fgColor
            strokeWidth: root.variant === "primary" ? 2.0 : 1.75
        }

        Text {
            visible: root.text.length > 0
            text: root.text
            color: root.fgColor
            font.family: studio.sansFont
            font.pixelSize: root.fontSize
            font.weight: (root.variant === "primary" || root.variant === "danger" || root.variant === "success" || root.active)
                         ? Font.DemiBold : Font.Medium
            elide: Text.ElideRight
        }
    }

    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: root.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onPressed: if (root.enabled) root.forceActiveFocus()
        onClicked: if (root.enabled) root.clicked()
    }

    ToolTip.visible: root.tooltipText.length > 0 && ma.containsMouse
    ToolTip.delay: 450
    ToolTip.text: root.tooltipText
}
