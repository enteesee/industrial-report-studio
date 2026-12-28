import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Custom 2026 Dropdown hoàn toàn — thay ComboBox mặc định của Qt (không còn mũi tên thô cổ 2020)
Item {
    id: root
    property var model: []
    property string textRole: "label"
    property string subtitleRole: ""
    property string swatchRole: ""
    property int currentIndex: 0
    property string trailingText: ""
    property color swatchColor: "transparent"
    property bool compact: false
    property bool ghost: false
    property int popupMinWidth: 0
    signal activated(int index)

    activeFocusOnTab: root.enabled
    implicitHeight: compact ? 30 : 36
    implicitWidth: 180

    function _itemAt(idx) {
        if (!model || idx < 0 || idx >= model.length) return null
        return model[idx]
    }

    function _labelOf(item) {
        if (item === null || item === undefined) return ""
        if (typeof item === "string") return item
        return String(item[textRole] || item.name || item.label || item.id || "")
    }

    function _subOf(item) {
        if (!item || typeof item !== "object" || !subtitleRole) return ""
        return String(item[subtitleRole] || "")
    }

    function _swatchOf(item) {
        if (!item || typeof item !== "object" || !swatchRole) return ""
        return String(item[swatchRole] || "")
    }

    readonly property string displayText: _labelOf(_itemAt(currentIndex))

    // Focus ring chuẩn WCAG 2.1 SC 1.4.11
    Rectangle {
        anchors.fill: parent
        anchors.margins: -2
        radius: DesignTokens.rMd + 2
        color: "transparent"
        border.width: root.activeFocus ? 2 : 0
        border.color: studio.palette.focusRing
        Behavior on border.width { NumberAnimation { duration: DesignTokens.animFast } }
    }

    Rectangle {
        id: trigger
        anchors.fill: parent
        radius: DesignTokens.rMd
        color: {
            if (!root.enabled) return studio.palette.disabledBg
            if (root.ghost) return (popup.opened || triggerMa.containsMouse) ? studio.palette.surfaceHover : "transparent"
            if (popup.opened) return studio.palette.surfaceActive
            if (triggerMa.containsMouse) return studio.palette.surfaceHover
            return studio.palette.surfaceAlt
        }
        border.width: root.ghost ? (popup.opened ? 1 : 0) : 1
        border.color: !root.enabled
                      ? studio.palette.disabledBorder
                      : (popup.opened ? studio.palette.focusRing : (triggerMa.containsMouse ? studio.palette.borderStrong : studio.palette.border))

        Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }
        Behavior on border.color { ColorAnimation { duration: DesignTokens.animFast } }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: root.ghost ? 8 : 10
            anchors.rightMargin: 8
            spacing: 7

            Rectangle {
                visible: root.swatchColor !== Qt.color("transparent") && String(root.swatchColor) !== "#00000000"
                width: 10
                height: 10
                radius: 3
                color: root.swatchColor
                border.width: 1
                border.color: studio.uiTheme === "dark" ? Qt.rgba(1, 1, 1, 0.18) : Qt.rgba(0, 0, 0, 0.12)
            }

            Text {
                Layout.fillWidth: true
                text: root.displayText
                color: !root.enabled ? studio.palette.disabledText : (root.ghost ? studio.palette.textSecondary : studio.palette.text)
                font.family: studio.sansFont
                font.pixelSize: root.compact ? 11 : 12
                font.weight: Font.Medium
                elide: Text.ElideRight
            }

            Text {
                visible: root.trailingText.length > 0
                text: root.trailingText
                color: !root.enabled ? studio.palette.disabledText : studio.palette.textMuted
                font.family: studio.monoFont
                font.pixelSize: 10
            }

            IconGlyph {
                name: "chevron-down"
                width: 13
                height: 13
                strokeColor: !root.enabled ? studio.palette.disabledText : (popup.opened ? studio.palette.accentFg : studio.palette.textMuted)
                rotation: popup.opened ? 180 : 0
                Behavior on rotation { NumberAnimation { duration: DesignTokens.animFast; easing.type: Easing.OutCubic } }
            }
        }

        MouseArea {
            id: triggerMa
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: {
                if (popup.opened) popup.close()
                else popup.open()
            }
        }
    }

    Popup {
        id: popup
        y: root.height + 5
        x: 0
        width: Math.max(root.width, root.popupMinWidth)
        padding: 4
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent

        enter: Transition {
            NumberAnimation { property: "opacity"; from: 0.0; to: 1.0; duration: DesignTokens.animFast; easing.type: Easing.OutCubic }
        }
        exit: Transition {
            NumberAnimation { property: "opacity"; from: 1.0; to: 0.0; duration: DesignTokens.animInstant }
        }

        background: Item {
            // Soft layered elevation shadow (tương thích 100% cả software renderer offscreen!)
            Rectangle {
                anchors.fill: parent
                anchors.margins: -3
                anchors.topMargin: 2
                anchors.bottomMargin: -5
                radius: DesignTokens.rLg + 2
                color: studio.palette.shadowColor
                opacity: 0.35
            }
            Rectangle {
                anchors.fill: parent
                radius: DesignTokens.rLg
                color: studio.palette.surfaceRaised
                border.width: 1
                border.color: studio.palette.borderStrong
            }
        }

        contentItem: ListView {
            id: listView
            implicitHeight: Math.min(260, contentHeight)
            clip: true
            spacing: 2
            model: root.model

            ScrollBar.vertical: StudioScrollBar {}

            delegate: Rectangle {
                width: listView.width
                height: 32
                radius: DesignTokens.rSm
                property bool isCur: index === root.currentIndex
                color: isCur
                       ? (itemMa.containsMouse ? studio.palette.selectedHoverBg : studio.palette.selectedBg)
                       : (itemMa.containsMouse ? studio.palette.surfaceHover : "transparent")
                border.width: isCur ? 1 : 0
                border.color: studio.palette.selectedBorder

                Behavior on color { ColorAnimation { duration: DesignTokens.animInstant } }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 8
                    anchors.rightMargin: 8
                    spacing: 8

                    Rectangle {
                        property string sw: root._swatchOf(modelData)
                        visible: sw.length > 0
                        width: 10
                        height: 10
                        radius: 3
                        color: sw || "transparent"
                    }

                    Text {
                        Layout.fillWidth: true
                        text: root._labelOf(modelData)
                        color: isCur ? studio.palette.selectedAccent : studio.palette.text
                        font.family: studio.sansFont
                        font.pixelSize: 12
                        font.weight: isCur ? Font.DemiBold : Font.Normal
                        elide: Text.ElideRight
                    }

                    Text {
                        property string sub: root._subOf(modelData)
                        visible: sub.length > 0
                        text: sub
                        color: studio.palette.textMuted
                        font.family: studio.monoFont
                        font.pixelSize: 10
                    }

                    IconGlyph {
                        visible: isCur
                        name: "check"
                        width: 13
                        height: 13
                        strokeColor: studio.palette.selectedAccent
                        strokeWidth: 2.0
                    }
                }

                MouseArea {
                    id: itemMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        popup.close()
                        root.activated(index)
                    }
                }
            }
        }
    }
}
