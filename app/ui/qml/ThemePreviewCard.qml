import QtQuick
import QtQuick.Layouts

// Thẻ xem trước trực quan từng theme công nghiệp 2026 (mini slide + dải bảng màu chart + check chọn)
Rectangle {
    id: card
    property var themeData: ({})
    property bool selected: false
    signal clicked()

    radius: DesignTokens.rMd
    color: selected
           ? (ma.containsMouse ? studio.palette.selectedHoverBg : studio.palette.selectedBg)
           : (ma.containsMouse ? studio.palette.surfaceHover : studio.palette.surfaceRaised)
    border.width: selected ? 1.5 : 1
    border.color: selected ? studio.palette.selectedBorder : (ma.containsMouse ? studio.palette.borderStrong : studio.palette.border)
    implicitHeight: 96

    Behavior on border.color { ColorAnimation { duration: DesignTokens.animFast } }
    Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 7
        spacing: 6

        // Miniature slide mockup sắc nét vẽ từ token theme
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 54
            radius: Math.min(8, Math.max(2, Number(themeData.corner_radius !== undefined ? themeData.corner_radius : 5)))
            color: themeData.bg_color || "#11151B"
            border.width: 1
            border.color: themeData.border_color || "#2C3748"
            clip: true

            // Thanh nhấn mảnh trên cùng
            Rectangle {
                anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                height: 3; color: themeData.accent_color || "#F07822"
            }

            // Tiêu đề + tag giả lập
            Rectangle { x: 8; y: 9; width: parent.width * 0.54; height: 5; radius: 2; color: themeData.text_color || "#F1F5F9" }
            Rectangle { x: parent.width - 28; y: 9; width: 20; height: 5; radius: 2; color: themeData.surface_alt_color || "#202834" }

            // 3 thẻ KPI mini có vạch RAG + thanh tiến độ
            Row {
                x: 8; y: 20; spacing: 5
                width: parent.width - 16
                height: 34
                Repeater {
                    model: 3
                    Rectangle {
                        width: (parent.width - 10) / 3
                        height: 34
                        radius: 3
                        color: themeData.surface_color || "#181E27"
                        border.width: 1
                        border.color: themeData.border_color || "#2C3748"

                        Rectangle {
                            anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                            height: 2
                            color: index === 0 ? "#22C55E" : (index === 1 ? (themeData.accent_color || "#F07822") : "#EF4444")
                        }
                        Rectangle { x: 5; y: 7; width: parent.width * 0.52; height: 2.5; radius: 1; color: themeData.muted_color || "#94A3B8" }
                        Rectangle { x: 5; y: 14; width: parent.width * 0.72; height: 5; radius: 1.5; color: themeData.text_color || "#F1F5F9" }
                        Rectangle {
                            x: 5; y: 24; width: parent.width - 10; height: 3; radius: 1.5
                            color: themeData.surface_alt_color || "#202834"
                            Rectangle {
                                width: parent.width * (index === 0 ? 0.88 : (index === 1 ? 0.65 : 0.45))
                                height: parent.height; radius: 1.5
                                color: index === 0 ? "#22C55E" : (index === 1 ? (themeData.accent_color || "#F07822") : "#EF4444")
                            }
                        }
                    }
                }
            }
        }

        // Tên theme + chấm palette + icon check khi chọn
        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Row {
                spacing: 3
                Repeater {
                    model: (themeData.chart_palette || [themeData.accent_color || "#F07822", "#5B8DEF", "#2EB872"]).slice(0, 3)
                    Rectangle {
                        width: 7; height: 7; radius: 3.5
                        color: modelData
                    }
                }
            }

            Text {
                Layout.fillWidth: true
                text: themeData.name || themeData.id || ""
                color: selected ? studio.palette.selectedText : studio.palette.text
                font.family: studio.sansFont
                font.pixelSize: 11
                font.weight: selected ? Font.DemiBold : Font.Medium
                elide: Text.ElideRight
            }

            IconGlyph {
                visible: card.selected
                name: "check"
                width: 13; height: 13
                strokeColor: studio.palette.selectedAccent
                strokeWidth: 2.2
            }
        }
    }

    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: card.clicked()
    }
}
