import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Thẻ xem trước 6 hệ thiết kế trực quan: mỗi theme vẽ đúng ngôn ngữ kiến trúc riêng (Editorial / Data Journalism / Swiss / Blueprint / Glass / Duotone)
Rectangle {
    id: card
    property var themeData: ({})
    property bool selected: false
    signal clicked()

    property bool tLight: Boolean(themeData.is_light)
    property string tLang: String(themeData.design_language || (tLight ? "editorial" : "data_journalism"))
    property string tBg: themeData.bg_color || "#F7F3EC"
    property string tBgEnd: themeData.bg_gradient_end || tBg
    property string tSurface: themeData.surface_color || "#FDFBF7"
    property string tSurfaceAlt: themeData.surface_alt_color || "#EDE6DA"
    property string tBorder: themeData.border_color || "#CFC5B4"
    property string tText: themeData.text_color || "#171614"
    property string tMuted: themeData.muted_color || "#534E46"
    property string tAccent: themeData.accent_color || "#B5381A"
    property string tAccent2: themeData.accent_secondary || tAccent
    property var tPalette: (themeData.chart_palette && themeData.chart_palette.length >= 3)
                           ? themeData.chart_palette
                           : [tAccent, tAccent2, "#8A6216", "#2E6B4E"]
    property int tRadius: Math.min(10, Math.max(0, Number(themeData.corner_radius !== undefined ? themeData.corner_radius : 4)))
    property string tTitleFont: studio.resolvePreviewFont(String(themeData.title_font_family || themeData.font_family || "Be Vietnam Pro"))

    radius: DesignTokens.rMd
    color: selected
           ? (ma.containsMouse ? studio.palette.selectedHoverBg : studio.palette.selectedBg)
           : (ma.containsMouse ? studio.palette.surfaceHover : studio.palette.surfaceRaised)
    border.width: selected ? 1.5 : 1
    border.color: selected ? studio.palette.selectedBorder : (ma.containsMouse ? studio.palette.borderStrong : studio.palette.border)
    implicitHeight: 152

    Behavior on border.color { ColorAnimation { duration: DesignTokens.animFast } }
    Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 8
        spacing: 6

        // Miniature slide đặc trưng từng ngôn ngữ thiết kế
        Rectangle {
            id: miniCanvas
            Layout.fillWidth: true
            Layout.preferredHeight: 96
            radius: card.tLang === "swiss" ? 0 : Math.min(8, Math.max(2, card.tRadius))
            color: card.tBg
            border.width: 1
            border.color: card.tBorder
            clip: true

            // Nền đặc trưng (Gradient Glass / Grid Blueprint)
            Canvas {
                anchors.fill: parent
                property string lang: card.tLang
                property string cBg: card.tBg
                property string cEnd: card.tBgEnd
                property string cAcc: card.tAccent
                property string cAcc2: card.tAccent2
                property string cBdr: card.tBorder
                onLangChanged: requestPaint()
                onCBgChanged: requestPaint()
                onPaint: {
                    var ctx = getContext("2d")
                    ctx.reset()
                    if (lang === "glass") {
                        var g = ctx.createLinearGradient(0, 0, width, height)
                        g.addColorStop(0, cBg)
                        g.addColorStop(1, cEnd)
                        ctx.fillStyle = g
                        ctx.fillRect(0, 0, width, height)
                        var r1 = ctx.createRadialGradient(width * 0.82, height * 0.18, 2, width * 0.82, height * 0.18, width * 0.45)
                        var ca2 = Qt.color(cAcc2)
                        r1.addColorStop(0, Qt.rgba(ca2.r, ca2.g, ca2.b, 0.36))
                        r1.addColorStop(1, "transparent")
                        ctx.fillStyle = r1
                        ctx.fillRect(0, 0, width, height)
                        var r2 = ctx.createRadialGradient(width * 0.15, height * 0.88, 2, width * 0.15, height * 0.88, width * 0.38)
                        var ca1 = Qt.color(cAcc)
                        r2.addColorStop(0, Qt.rgba(ca1.r, ca1.g, ca1.b, 0.28))
                        r2.addColorStop(1, "transparent")
                        ctx.fillStyle = r2
                        ctx.fillRect(0, 0, width, height)
                    } else if (lang === "blueprint") {
                        ctx.strokeStyle = cBdr
                        ctx.globalAlpha = 0.28
                        ctx.lineWidth = 0.8
                        for (var x = 14; x < width; x += 14) {
                            ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, height); ctx.stroke()
                        }
                        for (var y = 14; y < height; y += 14) {
                            ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(width, y); ctx.stroke()
                        }
                        ctx.globalAlpha = 0.85
                        ctx.strokeStyle = cAcc
                        ctx.lineWidth = 1
                        ctx.strokeRect(5, 5, width - 10, height - 10)
                    }
                }
            }

            // 1. EDITORIAL MINI
            Item {
                visible: card.tLang === "editorial"
                anchors.fill: parent
                Rectangle {
                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right
                    width: parent.width * 0.34; color: card.tAccent2
                    Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 3; color: card.tAccent }
                    Text {
                        anchors.centerIn: parent; text: "Q4"
                        color: "#F7F3EC"; font.family: card.tTitleFont; font.pixelSize: 22; font.weight: Font.Bold
                    }
                }
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 8; anchors.rightMargin: parent.width * 0.37; spacing: 4
                    Rectangle { Layout.fillWidth: true; height: 1; color: card.tBorder; Rectangle { width: 24; height: 2; color: card.tAccent } }
                    Text { text: "Báo cáo Điều hành"; color: card.tText; font.family: card.tTitleFont; font.pixelSize: 10; font.weight: Font.Bold; Layout.fillWidth: true; elide: Text.ElideRight }
                    RowLayout {
                        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 6
                        Column {
                            Layout.fillWidth: true; spacing: 1
                            Text { text: "79.4%"; color: card.tText; font.family: card.tTitleFont; font.pixelSize: 13; font.weight: Font.Bold }
                            Text { text: "OEE Xưởng"; color: card.tMuted; font.family: studio.sansFont; font.pixelSize: 7 }
                        }
                        Rectangle { width: 1; Layout.fillHeight: true; color: card.tBorder }
                        Column {
                            Layout.fillWidth: true; spacing: 1
                            Text { text: "14.8k"; color: card.tAccent; font.family: card.tTitleFont; font.pixelSize: 13; font.weight: Font.Bold }
                            Text { text: "Sản lượng"; color: card.tMuted; font.family: studio.sansFont; font.pixelSize: 7 }
                        }
                    }
                }
            }

            // 2. DATA JOURNALISM DARK MINI
            Item {
                visible: card.tLang === "data_journalism"
                anchors.fill: parent
                Row {
                    anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 3
                    Rectangle { width: parent.width * 0.68; height: 3; color: card.tAccent }
                    Rectangle { width: parent.width * 0.32; height: 3; color: card.tAccent2 }
                }
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 8; anchors.topMargin: 9; spacing: 5
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "OEE ANALYTICS"; color: card.tAccent; font.family: studio.monoFont; font.pixelSize: 8; font.weight: Font.Bold }
                        Item { Layout.fillWidth: true }
                        Text { text: "79.4%"; color: card.tText; font.family: studio.monoFont; font.pixelSize: 11; font.weight: Font.Bold }
                    }
                    RowLayout {
                        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 4
                        Repeater {
                            model: [0.88, 0.56, 0.78, 0.94, 0.72, 0.84]
                            Item {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                Rectangle {
                                    anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
                                    height: Math.max(6, parent.height * modelData)
                                    color: index === 1 ? "#F87171" : (index === 3 ? card.tAccent : (index === 5 ? card.tAccent2 : card.tSurfaceAlt))
                                }
                            }
                        }
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: card.tAccent2; opacity: 0.7 }
                }
            }

            // 3. SWISS INDUSTRIAL MINI
            Item {
                visible: card.tLang === "swiss"
                anchors.fill: parent
                Rectangle {
                    anchors.top: parent.top; anchors.right: parent.right
                    width: parent.width * 0.32; height: parent.height * 0.68; color: card.tAccent
                    Text { anchors.centerIn: parent; text: "01"; color: "#FFFFFF"; font.family: studio.sansFont; font.pixelSize: 22; font.weight: Font.Bold }
                }
                Rectangle {
                    anchors.bottom: parent.bottom; anchors.right: parent.right
                    width: parent.width * 0.32; height: parent.height * 0.32; color: "#111317"
                }
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 8; anchors.rightMargin: parent.width * 0.36; spacing: 4
                    Rectangle { Layout.fillWidth: true; height: 2.5; color: "#111317" }
                    Text { text: "SWISS GRID"; color: card.tText; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Bold }
                    Text { text: "84.2%"; color: card.tText; font.family: studio.sansFont; font.pixelSize: 16; font.weight: Font.Bold }
                    Rectangle { Layout.fillWidth: true; height: 1; color: "#111317" }
                    Row {
                        spacing: 4
                        Rectangle { width: 6; height: 6; color: card.tAccent }
                        Text { text: "MODULE 12-COL"; color: card.tMuted; font.family: studio.monoFont; font.pixelSize: 7 }
                    }
                }
            }

            // 4. TECHNICAL BLUEPRINT MINI
            Item {
                visible: card.tLang === "blueprint"
                anchors.fill: parent
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 10; spacing: 4
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "DWG // CAD-Q4"; color: card.tAccent; font.family: studio.monoFont; font.pixelSize: 8; font.weight: Font.Bold }
                        Item { Layout.fillWidth: true }
                        Text { text: "16:9"; color: card.tMuted; font.family: studio.monoFont; font.pixelSize: 7 }
                    }
                    RowLayout {
                        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 6
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            color: card.tSurface; border.width: 1; border.color: card.tAccent
                            Column {
                                anchors.centerIn: parent; spacing: 1
                                Text { text: "[01] OEE"; color: card.tAccent; font.family: studio.monoFont; font.pixelSize: 7; anchors.horizontalCenter: parent.horizontalCenter }
                                Text { text: "79.4%"; color: card.tText; font.family: studio.monoFont; font.pixelSize: 11; font.weight: Font.Bold; anchors.horizontalCenter: parent.horizontalCenter }
                            }
                        }
                        Rectangle {
                            Layout.preferredWidth: 52; Layout.fillHeight: true
                            color: card.tSurfaceAlt; border.width: 1; border.color: card.tBorder
                            Column {
                                anchors.centerIn: parent; spacing: 2
                                Text { text: "REV 2.0"; color: card.tAccent2; font.family: studio.monoFont; font.pixelSize: 7; font.weight: Font.Bold }
                                Text { text: "OK/STD"; color: card.tText; font.family: studio.monoFont; font.pixelSize: 7 }
                            }
                        }
                    }
                }
            }

            // 5. MODERN GLASS MINI
            Item {
                visible: card.tLang === "glass"
                anchors.fill: parent
                RowLayout {
                    anchors.fill: parent; anchors.margins: 8; spacing: 6
                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 58
                        radius: 8
                        color: DesignTokens.withAlpha(card.tSurface, 0.76)
                        border.width: 1; border.color: DesignTokens.withAlpha(card.tBorder, 0.85)
                        ColumnLayout {
                            anchors.fill: parent; anchors.margins: 7; spacing: 3
                            Rectangle { width: 22; height: 3; radius: 1.5; color: card.tAccent }
                            Text { text: "Glass Deck"; color: card.tText; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Bold }
                            Text { text: "79.4%"; color: card.tAccent; font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.Bold }
                            Item { Layout.fillHeight: true }
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 42; spacing: 5
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true; radius: 7
                            color: DesignTokens.withAlpha(card.tSurfaceAlt, 0.78)
                            border.width: 1; border.color: DesignTokens.withAlpha(card.tAccent, 0.65)
                            Text { anchors.centerIn: parent; text: "+3.1%"; color: card.tText; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                        }
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true; radius: 7
                            color: DesignTokens.withAlpha(card.tSurfaceAlt, 0.72)
                            border.width: 1; border.color: DesignTokens.withAlpha(card.tBorder, 0.7)
                            Text { anchors.centerIn: parent; text: "CAPA"; color: card.tMuted; font.family: studio.monoFont; font.pixelSize: 8; font.weight: Font.Bold }
                        }
                    }
                }
            }

            // 6. DUOTONE MANUFACTURING MINI
            Item {
                visible: card.tLang === "duotone"
                anchors.fill: parent
                Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 6; color: card.tAccent }
                Rectangle {
                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right
                    width: parent.width * 0.40; color: card.tAccent2
                    Rectangle {
                        width: 44; height: 44; radius: 22; anchors.centerIn: parent; color: card.tAccent
                        Text { anchors.centerIn: parent; text: "Q4"; color: "#FCF9F2"; font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.Bold }
                    }
                }
                ColumnLayout {
                    anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: parent.width * 0.43; anchors.topMargin: 8; anchors.bottomMargin: 8; spacing: 3
                    Rectangle {
                        height: 12; implicitWidth: 48; color: card.tAccent2
                        Text { anchors.centerIn: parent; text: "DUOTONE"; color: "#FFFFFF"; font.family: studio.monoFont; font.pixelSize: 6; font.weight: Font.Bold }
                    }
                    Text { text: "Sản Xuất"; color: card.tText; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Bold }
                    Text { text: "84.2%"; color: card.tAccent; font.family: studio.sansFont; font.pixelSize: 14; font.weight: Font.Bold }
                    Item { Layout.fillHeight: true }
                }
            }
        }

        // Tên theme + chấm palette + dấu chọn
        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Row {
                spacing: 3
                Repeater {
                    model: card.tPalette.slice(0, 4)
                    Rectangle {
                        width: 7; height: 7; radius: card.tLang === "swiss" ? 0 : 3.5
                        color: String(modelData)
                    }
                }
            }

            Text {
                Layout.fillWidth: true
                text: themeData.name || themeData.id || ""
                color: selected ? studio.palette.selectedText : studio.palette.text
                font.family: studio.sansFont
                font.pixelSize: 12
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

        // 1 dòng phân loại cực ngắn (best_for đầy đủ ở tooltip)
        Text {
            Layout.fillWidth: true
            text: themeData.category || (card.tLight ? "Nền sáng" : "Nền tối")
            color: studio.palette.textMuted
            font.family: studio.sansFont
            font.pixelSize: 10
            elide: Text.ElideRight
        }
    }

    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: card.clicked()
    }

    ToolTip.visible: ma.containsMouse && Boolean(themeData.best_for || themeData.tagline)
    ToolTip.delay: 380
    ToolTip.text: (themeData.best_for ? ("Hợp: " + themeData.best_for) : "")
                  + (themeData.tagline ? ("\n" + themeData.tagline) : "")
}
