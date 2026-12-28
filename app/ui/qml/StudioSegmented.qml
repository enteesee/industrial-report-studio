import QtQuick
import QtQuick.Layouts

// Custom 2026 Segmented Control (pill container + elevated active pill + smooth transitions)
Rectangle {
    id: root
    property var items: [] // Array of strings or { label: "..." }
    property int currentIndex: 0
    property bool compact: false
    signal activated(int index)

    radius: DesignTokens.rMd
    color: studio.uiTheme === "dark" ? studio.palette.bg : studio.palette.surfaceHover
    border.width: 1
    border.color: studio.palette.borderSubtle
    implicitHeight: compact ? 28 : 32
    implicitWidth: segRow.implicitWidth + 6

    RowLayout {
        id: segRow
        anchors.fill: parent
        anchors.margins: 3
        spacing: 2

        Repeater {
            model: root.items
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                implicitWidth: segTxt.implicitWidth + (root.compact ? 16 : 22)
                radius: DesignTokens.rSm
                property bool isSel: index === root.currentIndex
                color: isSel
                       ? studio.palette.selectedBg
                       : (segMa.containsMouse ? studio.palette.surfaceActive : "transparent")
                border.width: isSel ? 1 : 0
                border.color: studio.palette.selectedBorder

                Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

                Text {
                    id: segTxt
                    anchors.centerIn: parent
                    text: typeof modelData === "string" ? modelData : String(modelData.label || "")
                    color: isSel ? studio.palette.selectedAccent : (segMa.containsMouse ? studio.palette.text : studio.palette.textSecondary)
                    font.family: studio.sansFont
                    font.pixelSize: root.compact ? 11 : 12
                    font.weight: isSel ? Font.DemiBold : Font.Medium
                }

                MouseArea {
                    id: segMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        root.currentIndex = index
                        root.activated(index)
                    }
                }
            }
        }
    }
}
