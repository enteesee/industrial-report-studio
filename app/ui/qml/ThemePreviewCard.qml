import QtQuick
import QtQuick.Layouts

// Thẻ xem trước trực quan từng theme doanh nghiệp/công nghiệp: mini slide thật (KPI + Chart + Table) + nhãn SÁNG/TỐI + gợi ý loại báo cáo phù hợp
Rectangle {
    id: card
    property var themeData: ({})
    property bool selected: false
    signal clicked()

    property bool tLight: Boolean(themeData.is_light)
    property string tBg: themeData.bg_color || "#F4F6F9"
    property string tSurface: themeData.surface_color || "#FFFFFF"
    property string tSurfaceAlt: themeData.surface_alt_color || "#EBF0F6"
    property string tBorder: themeData.border_color || "#CBD5E1"
    property string tText: themeData.text_color || "#0F172A"
    property string tMuted: themeData.muted_color || "#475569"
    property string tAccent: themeData.accent_color || "#1D4ED8"
    property var tPalette: (themeData.chart_palette && themeData.chart_palette.length >= 3)
                           ? themeData.chart_palette
                           : [tAccent, "#0F766E", "#B45309", "#475569"]
    property int tRadius: Math.min(8, Math.max(2, Number(themeData.corner_radius !== undefined ? themeData.corner_radius : 5)))

    radius: DesignTokens.rMd
    color: selected
           ? (ma.containsMouse ? studio.palette.selectedHoverBg : studio.palette.selectedBg)
           : (ma.containsMouse ? studio.palette.surfaceHover : studio.palette.surfaceRaised)
    border.width: selected ? 1.5 : 1
    border.color: selected ? studio.palette.selectedBorder : (ma.containsMouse ? studio.palette.borderStrong : studio.palette.border)
    implicitHeight: 158

    Behavior on border.color { ColorAnimation { duration: DesignTokens.animFast } }
    Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 8
        spacing: 6

        // Miniature slide mockup thực tế: Header tiêu đề + 2 KPI có số thật + Biểu đồ cột + Dải bảng 2 hàng
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 88
            radius: card.tRadius
            color: card.tBg
            border.width: 1
            border.color: card.tBorder
            clip: true

            // Dải nhấn trên cùng giống PPTX
            Rectangle {
                anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                height: 3; color: card.tAccent
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.topMargin: 7; anchors.bottomMargin: 6
                anchors.leftMargin: 8; anchors.rightMargin: 8
                spacing: 5

                // Tiêu đề slide mẫu + badge SÁNG / TỐI
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text {
                        Layout.fillWidth: true
                        text: "OEE Xưởng A — Quý 4"
                        color: card.tText
                        font.family: studio.resolvePreviewFont(String(themeData.font_family || "Be Vietnam Pro"))
                        font.pixelSize: 9
                        font.weight: Font.Bold
                        elide: Text.ElideRight
                    }
                    Rectangle {
                        height: 13; radius: 3
                        implicitWidth: modeBadgeTxt.implicitWidth + 8
                        color: card.tSurfaceAlt
                        border.width: 1; border.color: card.tBorder
                        Text {
                            id: modeBadgeTxt
                            anchors.centerIn: parent
                            text: card.tLight ? "SÁNG" : "TỐI"
                            color: card.tAccent
                            font.family: studio.monoFont
                            font.pixelSize: 7
                            font.weight: Font.Bold
                        }
                    }
                }

                // Nội dung 2 cột: Trái = 2 thẻ KPI thật, Phải = Mini biểu đồ cột + 2 dòng bảng
                RowLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 6

                    // 2 thẻ KPI có số & delta thật
                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: 46
                        spacing: 4

                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            radius: Math.max(2, card.tRadius - 2)
                            color: card.tSurface; border.width: 1; border.color: card.tBorder
                            Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 2; color: card.tAccent }
                            RowLayout {
                                anchors.fill: parent; anchors.leftMargin: 5; anchors.rightMargin: 5; anchors.topMargin: 2
                                Text { text: "OEE"; color: card.tMuted; font.family: studio.sansFont; font.pixelSize: 7; font.weight: Font.DemiBold }
                                Item { Layout.fillWidth: true }
                                Text { text: "82.4%"; color: card.tText; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            radius: Math.max(2, card.tRadius - 2)
                            color: card.tSurface; border.width: 1; border.color: card.tBorder
                            Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 2; color: card.tLight ? "#147236" : "#22C55E" }
                            RowLayout {
                                anchors.fill: parent; anchors.leftMargin: 5; anchors.rightMargin: 5; anchors.topMargin: 2
                                Text { text: "SL"; color: card.tMuted; font.family: studio.sansFont; font.pixelSize: 7; font.weight: Font.DemiBold }
                                Item { Layout.fillWidth: true }
                                Text { text: "14.8k"; color: card.tText; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                            }
                        }
                    }

                    // Mini biểu đồ cột 4 màu palette + dải bảng gọn
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: 54
                        radius: Math.max(2, card.tRadius - 2)
                        color: card.tSurface
                        border.width: 1; border.color: card.tBorder

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 4
                            spacing: 3

                            // 4 cột biểu đồ thật theo chart_palette
                            RowLayout {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                spacing: 4
                                Repeater {
                                    model: [0.85, 0.58, 0.92, 0.72]
                                    Item {
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        Rectangle {
                                            anchors.bottom: parent.bottom
                                            anchors.left: parent.left; anchors.right: parent.right
                                            height: Math.max(5, parent.height * modelData)
                                            radius: 1.5
                                            color: String(card.tPalette[index % card.tPalette.length])
                                        }
                                    }
                                }
                            }

                            // Dải bảng mẫu nhỏ phía dưới
                            Rectangle {
                                Layout.fillWidth: true; height: 7; radius: 1.5
                                color: card.tSurfaceAlt
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 3; anchors.rightMargin: 3
                                    Rectangle { width: parent.width * 0.42; height: 2.5; radius: 1; color: card.tMuted }
                                    Item { Layout.fillWidth: true }
                                    Rectangle { width: parent.width * 0.22; height: 2.5; radius: 1; color: card.tAccent }
                                }
                            }
                        }
                    }
                }
            }
        }

        // Tên theme + chấm palette 4 màu + dấu chọn
        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Row {
                spacing: 3
                Repeater {
                    model: card.tPalette.slice(0, 4)
                    Rectangle {
                        width: 7; height: 7; radius: 3.5
                        color: String(modelData)
                    }
                }
            }

            Text {
                Layout.fillWidth: true
                text: themeData.name || themeData.id || ""
                color: selected ? studio.palette.selectedText : studio.palette.text
                font.family: studio.sansFont
                font.pixelSize: 11
                font.weight: Font.DemiBold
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

        // Ghi rõ hợp loại báo cáo nào ngay trên thẻ
        Text {
            Layout.fillWidth: true
            text: "Hợp: " + (themeData.best_for || themeData.tagline || "Báo cáo doanh nghiệp & công nghiệp")
            color: studio.palette.textMuted
            font.family: studio.sansFont
            font.pixelSize: 10
            wrapMode: Text.WordWrap
            maximumLineCount: 2
            elide: Text.ElideRight
            lineHeight: 1.2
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
