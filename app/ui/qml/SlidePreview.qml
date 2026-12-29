import QtQuick
import QtQuick.Layouts

// Trình xem trước Slide chuẩn 2026 — đồng nhất mật độ & chi tiết với PPTX native export (14 archetype × 6 theme)
Item {
    id: root
    property var slideData: ({})
    property var slideTheme: ({})
    property int slideIndex: 0
    property int totalSlides: 1
    property bool isProcessing: false
    property string slideSizeKey: "16:9"

    function aspectRatio() {
        if (slideSizeKey === "4:3") return 4.0 / 3.0
        if (slideSizeKey === "16:10") return 16.0 / 10.0
        if (slideSizeKey === "a4_landscape") return 11.693 / 8.268
        if (slideSizeKey === "a4_portrait") return 8.268 / 11.693
        return 16.0 / 9.0
    }

    function ragColor(rag) {
        var r = String(rag || "amber").toLowerCase()
        if (root.themeIsLight) {
            if (r === "green" || r === "đạt" || r === "ok") return "#147236"
            if (r === "red" || r === "nguy cơ" || r === "critical") return "#B91C1C"
            return "#8C5200"
        }
        if (r === "green" || r === "đạt" || r === "ok") return "#22C55E"
        if (r === "red" || r === "nguy cơ" || r === "critical") return "#EF4444"
        return "#EAB308"
    }

    function ragLabel(rag) {
        var r = String(rag || "amber").toLowerCase()
        if (r === "green" || r === "đạt" || r === "ok") return "ĐẠT"
        if (r === "red" || r === "nguy cơ" || r === "critical") return "NGUY CƠ"
        return "CẢNH BÁO"
    }

    function ragTint(rag, isLight) {
        var r = String(rag || "amber").toLowerCase()
        if (isLight) {
            if (r === "green" || r === "đạt" || r === "ok") return "#EBF9F0"
            if (r === "red" || r === "nguy cơ" || r === "critical") return "#FDECEC"
            return "#FEF6DC"
        }
        var c = Qt.color(ragColor(rag))
        return Qt.rgba(c.r, c.g, c.b, 0.18)
    }

    function isNumericCell(val) {
        var s = String(val || "").trim()
        if (!s) return false
        return /^[\+\-]?[0-9][0-9.,%\s]*(h|p|s|sp|ms|kWh|°C|mm\/s|PPM|ngày)?$/i.test(s)
    }

    function isStatusCell(val) {
        var u = String(val || "").trim().toUpperCase()
        return u === "NGUY CƠ" || u === "RED" || u === "CẢNH BÁO" || u === "AMBER" || u === "ĐẠT" || u === "GREEN"
    }

    function statusRag(val) {
        var u = String(val || "").trim().toUpperCase()
        if (u === "NGUY CƠ" || u === "RED") return "red"
        if (u === "ĐẠT" || u === "GREEN") return "green"
        return "amber"
    }

    property real targetRatio: aspectRatio()
    property real canvasW: Math.min(width - 12, (height - 12) * targetRatio)
    property real canvasH: canvasW / targetRatio
    property real sc: Math.max(0.46, Math.min(1.18, slideFrame.width / 820.0))
    property bool themeIsLight: Boolean(slideTheme.is_light)
    property string themeBg: slideTheme.bg_color || "#11151B"
    property string themeSurface: slideTheme.surface_color || "#181E27"
    property string themeSurfaceAlt: slideTheme.surface_alt_color || "#202834"
    property string themeBorder: slideTheme.border_color || "#2C3748"
    property string themeText: slideTheme.text_color || "#F1F5F9"
    property string themeMuted: slideTheme.muted_color || "#94A3B8"
    property string themeAccent: slideTheme.accent_color || "#F07822"
    property string themeFont: (slideTheme && slideTheme.font_family)
                               ? studio.resolvePreviewFont(String(slideTheme.font_family))
                               : studio.sansFont
    property string themeTitleFont: (slideTheme && slideTheme.title_font_family)
                                    ? studio.resolvePreviewFont(String(slideTheme.title_font_family))
                                    : themeFont
    property string themeMonoFont: (slideTheme && slideTheme.mono_font)
                                   ? studio.resolvePreviewFont(String(slideTheme.mono_font))
                                   : studio.monoFont
    property int themeCornerRadius: (slideTheme && slideTheme.corner_radius !== undefined)
                                    ? Math.max(0, Math.min(16, Math.round(Number(slideTheme.corner_radius))))
                                    : 5
    property real themeFontScale: {
        var bf = (slideTheme && slideTheme.base_font_size) ? Number(slideTheme.base_font_size) : 13
        return Math.max(0.88, Math.min(1.22, bf / 13.0))
    }
    property real themeTitleScale: {
        var tf = (slideTheme && slideTheme.title_font_size) ? Number(slideTheme.title_font_size) : 22
        return Math.max(0.85, Math.min(1.30, tf / 22.0))
    }
    property var themeChartPalette: (slideTheme.chart_palette && slideTheme.chart_palette.length > 0)
                                    ? slideTheme.chart_palette
                                    : [themeAccent, "#5B8DEF", "#2EB872", "#E5B43B", "#8B9CB3"]

    // Soft elevation shadow behind slide canvas
    Rectangle {
        width: slideFrame.width + 8
        height: slideFrame.height + 10
        anchors.centerIn: slideFrame
        anchors.verticalCenterOffset: 3
        radius: root.themeCornerRadius + 3
        color: studio.uiTheme === "dark" ? "#75000000" : "#220F172A"
    }

    Rectangle {
        id: slideFrame
        width: Math.max(220, root.canvasW)
        height: Math.max(130, root.canvasH)
        anchors.centerIn: parent
        color: root.themeBg
        border.width: root.isProcessing ? 2 : 1
        border.color: root.isProcessing ? root.themeAccent : root.themeBorder
        radius: root.themeCornerRadius
        clip: true

        Behavior on border.color { ColorAnimation { duration: DesignTokens.animHover } }

        // Dải nhấn công nghiệp tinh tế trên cùng
        Rectangle {
            anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
            height: Math.max(3, Math.round(4 * root.sc))
            color: root.themeAccent
            z: 5
        }

        // ==================== 1. COVER LAYOUT ====================
        Item {
            visible: String(slideData.layout || "").toLowerCase() === "cover"
            anchors.fill: parent

            // Thanh nhấn dọc bên trái
            Rectangle {
                anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
                width: Math.round(12 * root.sc)
                color: root.themeAccent
            }

            // Họa tiết lưới kỹ thuật cực nhẹ góc phải (ISA-101 precision feel)
            Canvas {
                anchors.top: parent.top; anchors.right: parent.right
                width: parent.width * 0.35; height: parent.height * 0.45
                opacity: root.themeIsLight ? 0.14 : 0.10
                onPaint: {
                    var ctx = getContext("2d")
                    ctx.reset()
                    ctx.strokeStyle = root.themeMuted
                    ctx.lineWidth = 1
                    var step = 22
                    for (var x = step; x < width; x += step) {
                        ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, height); ctx.stroke()
                    }
                    for (var y = step; y < height; y += step) {
                        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(width, y); ctx.stroke()
                    }
                }
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.leftMargin: Math.round(40 * root.sc)
                anchors.rightMargin: Math.round(32 * root.sc)
                anchors.topMargin: Math.round(30 * root.sc)
                anchors.bottomMargin: Math.round(18 * root.sc)
                spacing: Math.round(14 * root.sc)

                // Nhãn kỹ thuật phía trên
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Rectangle {
                        height: Math.round(22 * root.sc)
                        radius: 4
                        implicitWidth: badgeCoverTxt.implicitWidth + 14
                        color: DesignTokens.withAlpha(root.themeAccent, root.themeIsLight ? 0.14 : 0.18)
                        border.width: 1
                        border.color: DesignTokens.withAlpha(root.themeAccent, 0.45)
                        Text {
                            id: badgeCoverTxt
                            anchors.centerIn: parent
                            text: "INDUSTRIAL REPORT STUDIO  //  BÁO CÁO VẬN HÀNH & KỸ THUẬT"
                            color: root.themeAccent
                            font.family: studio.monoFont
                            font.pixelSize: Math.max(8, Math.round(9.5 * root.sc))
                            font.weight: Font.Bold
                        }
                    }
                    Item { Layout.fillWidth: true }
                }

                // Khung chính nội dung bìa
                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: root.themeCornerRadius
                    color: root.themeSurface
                    border.width: 1
                    border.color: root.themeBorder

                    Rectangle {
                        anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                        height: 3; color: root.themeAccent; radius: root.themeCornerRadius
                    }

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: Math.round(22 * root.sc)
                        spacing: Math.round(12 * root.sc)

                        Text {
                            Layout.fillWidth: true
                            text: slideData.title || "Báo cáo Vận hành & Cải tiến Công nghiệp"
                            color: root.themeText
                            font.family: root.themeTitleFont
                            font.pixelSize: Math.round(Math.max(18, Math.min(28, 25 * root.sc)))
                            font.weight: Font.Bold
                            font.letterSpacing: -0.4
                            wrapMode: Text.WordWrap
                            lineHeight: 1.15
                        }

                        Text {
                            visible: text.length > 0
                            Layout.fillWidth: true
                            text: slideData.conclusion || ""
                            color: root.themeMuted
                            font.family: studio.sansFont
                            font.pixelSize: Math.round(Math.max(11, 13 * root.sc))
                            wrapMode: Text.WordWrap
                            lineHeight: 1.3
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: root.themeBorder; Layout.topMargin: 4 }

                        // Lưới 2 cột siêu dữ liệu báo cáo (phạm vi, đối tượng, kỳ, chuẩn)
                        GridLayout {
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: Math.round(14 * root.sc)
                            rowSpacing: Math.round(8 * root.sc)

                            Repeater {
                                model: (slideData.bullets || []).slice(0, 4)
                                Rectangle {
                                    Layout.fillWidth: true
                                    implicitHeight: Math.max(36, covMetaTxt.implicitHeight + 14)
                                    radius: 5
                                    color: root.themeSurfaceAlt
                                    border.width: 1
                                    border.color: root.themeBorder
                                    RowLayout {
                                        anchors.fill: parent; anchors.margins: 8; spacing: 8
                                        Rectangle { width: 3; Layout.fillHeight: true; radius: 1.5; color: root.themeAccent }
                                        Text {
                                            id: covMetaTxt
                                            Layout.fillWidth: true
                                            text: String(modelData)
                                            color: root.themeText
                                            font.family: studio.sansFont
                                            font.pixelSize: Math.max(9, Math.round(10.5 * root.sc))
                                            wrapMode: Text.WordWrap
                                        }
                                    }
                                }
                            }
                        }

                        Item { Layout.fillHeight: true }
                    }
                }

                // Footer bìa
                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        Layout.fillWidth: true
                        text: slideData.source || "Industrial Report Studio"
                        color: root.themeMuted
                        font.family: studio.sansFont
                        font.pixelSize: Math.max(8, Math.round(9.5 * root.sc))
                        elide: Text.ElideRight
                    }
                    Text {
                        text: "01 / " + String(Math.max(1, totalSlides)).padStart(2, "0")
                        color: root.themeMuted
                        font.family: studio.monoFont
                        font.pixelSize: Math.max(8, Math.round(9.5 * root.sc))
                        font.weight: Font.Bold
                    }
                }
            }
        }

        // ==================== 2. CÁC SLIDE NỘI DUNG (13 ARCHETYPE CÒN LẠI) ====================
        ColumnLayout {
            visible: String(slideData.layout || "").toLowerCase() !== "cover"
            anchors.fill: parent
            anchors.topMargin: Math.round(14 * root.sc)
            anchors.bottomMargin: Math.round(10 * root.sc)
            anchors.leftMargin: Math.round(22 * root.sc)
            anchors.rightMargin: Math.round(22 * root.sc)
            spacing: Math.round(8 * root.sc)

            // Header Action Title + Layout Pill
            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Text {
                    Layout.fillWidth: true
                    text: slideData.title || ("Slide " + (slideIndex + 1))
                    color: root.themeText
                    font.family: root.themeTitleFont
                    font.pixelSize: Math.round(Math.max(12, Math.min(22, 18.0 * root.sc * root.themeTitleScale)))
                    font.weight: Font.Bold
                    font.letterSpacing: -0.3
                    elide: Text.ElideRight
                }
                Rectangle {
                    color: root.themeSurfaceAlt
                    border.width: 1
                    border.color: root.themeBorder
                    radius: Math.min(root.themeCornerRadius, 6)
                    implicitWidth: tagText.implicitWidth + 12
                    implicitHeight: Math.round(20 * root.sc)
                    Text {
                        id: tagText
                        anchors.centerIn: parent
                        text: String(slideData.layout || "AGENDA").toUpperCase()
                        color: root.themeAccent
                        font.family: root.themeMonoFont
                        font.pixelSize: Math.max(7.5, Math.round(9 * root.sc))
                        font.weight: Font.Bold
                    }
                }
            }

            // Hộp Kết luận điều hành (Executive Takeaway Banner)
            Rectangle {
                visible: String(slideData.conclusion || "").length > 0
                Layout.fillWidth: true
                implicitHeight: concText.implicitHeight + Math.round(12 * root.sc)
                radius: Math.max(0, root.themeCornerRadius - 1)
                color: root.themeSurface
                border.width: 1
                border.color: root.themeBorder

                Rectangle {
                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
                    width: 4; radius: 2; color: root.themeAccent
                }
                Text {
                    id: concText
                    anchors.fill: parent
                    anchors.leftMargin: Math.round(13 * root.sc)
                    anchors.rightMargin: Math.round(10 * root.sc)
                    anchors.topMargin: Math.round(6 * root.sc)
                    anchors.bottomMargin: Math.round(6 * root.sc)
                    text: slideData.conclusion || ""
                    color: root.themeText
                    font.family: root.themeFont
                    font.pixelSize: Math.max(9.0, Math.round(11.5 * root.sc * root.themeFontScale))
                    font.weight: Font.Medium
                    wrapMode: Text.WordWrap
                }
            }

            // ==================== VÙNG NỘI DUNG CHÍNH THEO TỪNG ARCHETYPE ====================
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true

                // ---------- A. KPI LAYOUT (GIÀU NGỮ CẢNH: VALUE + TARGET + SPARKLINE + PROGRESS + REASON + RAG PILL) ----------
                ColumnLayout {
                    visible: String(slideData.layout || "") === "kpi"
                    anchors.fill: parent
                    spacing: Math.round(9 * root.sc)

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: Math.round(9 * root.sc)

                        Repeater {
                            model: (slideData.kpis || []).slice(0, 4)
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                radius: root.themeCornerRadius
                                color: root.themeSurface
                                border.width: 1
                                border.color: root.themeBorder
                                clip: true

                                property color rCol: root.ragColor(modelData.rag)
                                property var spark: modelData.sparkline || []
                                property real progVal: modelData.progress !== undefined ? Math.max(0, Math.min(100, Number(modelData.progress))) : (String(modelData.rag) === "green" ? 96 : (String(modelData.rag) === "red" ? 64 : 84))

                                // Top RAG accent bar
                                Rectangle {
                                    anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                                    height: 3; color: parent.rCol
                                }

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.topMargin: Math.round(11 * root.sc)
                                    anchors.bottomMargin: Math.round(9 * root.sc)
                                    anchors.leftMargin: Math.round(10 * root.sc)
                                    anchors.rightMargin: Math.round(10 * root.sc)
                                    spacing: Math.round(6 * root.sc)

                                    // Row 1: Label + Soft RAG Pill
                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 4
                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData.label || "KPI"
                                            color: root.themeMuted
                                            font.family: studio.sansFont
                                            font.pixelSize: Math.max(9, Math.round(10.5 * root.sc))
                                            font.weight: Font.DemiBold
                                            elide: Text.ElideRight
                                        }
                                        Rectangle {
                                            height: Math.round(17 * root.sc)
                                            radius: 4
                                            implicitWidth: pillRow.implicitWidth + 10
                                            color: root.ragTint(modelData.rag, root.themeIsLight)
                                            Row {
                                                id: pillRow; anchors.centerIn: parent; spacing: 4
                                                Rectangle { width: 5; height: 5; radius: 2.5; anchors.verticalCenter: parent.verticalCenter; color: root.ragColor(modelData.rag) }
                                                Text {
                                                    text: root.ragLabel(modelData.rag)
                                                    color: root.ragColor(modelData.rag)
                                                    font.family: studio.monoFont
                                                    font.pixelSize: Math.max(7.5, Math.round(8.5 * root.sc))
                                                    font.weight: Font.Bold
                                                }
                                            }
                                        }
                                    }

                                    // Row 2: Hero Metric + Unit
                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 5
                                        Text {
                                            text: String(modelData.value || "—")
                                            color: root.themeText
                                            font.family: studio.sansFont
                                            font.pixelSize: Math.round(Math.max(16, Math.min(28, 25 * root.sc)))
                                            font.weight: Font.Bold
                                            font.letterSpacing: -0.6
                                        }
                                        Text {
                                            Layout.alignment: Qt.AlignBottom
                                            Layout.bottomMargin: 3
                                            text: String(modelData.unit || "")
                                            color: root.themeMuted
                                            font.family: studio.monoFont
                                            font.pixelSize: Math.max(9, Math.round(11 * root.sc))
                                            font.weight: Font.Medium
                                        }
                                        Item { Layout.fillWidth: true }
                                    }

                                    // Row 3: Delta + Target comparison
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 2
                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData.delta || ""
                                            color: root.ragColor(modelData.rag)
                                            font.family: studio.monoFont
                                            font.pixelSize: Math.max(8.5, Math.round(9.5 * root.sc))
                                            font.weight: Font.DemiBold
                                            elide: Text.ElideRight
                                        }
                                        Text {
                                            visible: text.length > 0
                                            Layout.fillWidth: true
                                            text: modelData.target || ""
                                            color: root.themeMuted
                                            font.family: studio.sansFont
                                            font.pixelSize: Math.max(8, Math.round(9.5 * root.sc))
                                            elide: Text.ElideRight
                                        }
                                    }

                                    // Row 4: Native Sparkline Trend Chart (fills card cleanly without bottom void!)
                                    Rectangle {
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        Layout.minimumHeight: Math.round(42 * root.sc)
                                        Layout.maximumHeight: Math.round(120 * root.sc)
                                        radius: 5
                                        color: root.themeSurfaceAlt
                                        border.width: 1
                                        border.color: root.themeBorder

                                        Canvas {
                                            id: sparkCanvas
                                            anchors.fill: parent
                                            anchors.margins: 6
                                            property var pts: modelData.sparkline || []
                                            property string lineCol: root.ragColor(modelData.rag)
                                            property string mutedCol: root.themeMuted
                                            onPtsChanged: requestPaint()
                                            onLineColChanged: requestPaint()
                                            onWidthChanged: requestPaint()
                                            onHeightChanged: requestPaint()

                                            onPaint: {
                                                var ctx = getContext("2d")
                                                ctx.reset()
                                                var arr = pts
                                                if (!arr || arr.length < 2) {
                                                    // Fallback subtle baseline bars
                                                    arr = [72, 76, 75, 78, 80]
                                                }
                                                var minV = Number(arr[0]), maxV = Number(arr[0])
                                                for (var i = 1; i < arr.length; i++) {
                                                    var v = Number(arr[i])
                                                    if (v < minV) minV = v
                                                    if (v > maxV) maxV = v
                                                }
                                                var span = Math.max(0.001, maxV - minV)
                                                var padY = 4
                                                var plotH = Math.max(8, height - padY * 2)
                                                var stepX = width / Math.max(1, arr.length - 1)

                                                // Subtle area fill
                                                ctx.beginPath()
                                                for (var j = 0; j < arr.length; j++) {
                                                    var x = j * stepX
                                                    var y = padY + plotH - ((Number(arr[j]) - minV) / span) * plotH
                                                    if (j === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
                                                }
                                                ctx.lineTo(width, height)
                                                ctx.lineTo(0, height)
                                                ctx.closePath()
                                                var c = Qt.color(lineCol)
                                                ctx.fillStyle = Qt.rgba(c.r, c.g, c.b, 0.16)
                                                ctx.fill()

                                                // Crisp sparkline polyline
                                                ctx.beginPath()
                                                for (var k = 0; k < arr.length; k++) {
                                                    var px = k * stepX
                                                    var py = padY + plotH - ((Number(arr[k]) - minV) / span) * plotH
                                                    if (k === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py)
                                                }
                                                ctx.strokeStyle = lineCol
                                                ctx.lineWidth = 1.8
                                                ctx.stroke()

                                                // Highlight last point dot
                                                var lx = (arr.length - 1) * stepX
                                                var ly = padY + plotH - ((Number(arr[arr.length - 1]) - minV) / span) * plotH
                                                ctx.beginPath()
                                                ctx.arc(lx, ly, 3.0, 0, Math.PI * 2)
                                                ctx.fillStyle = lineCol
                                                ctx.fill()
                                            }
                                        }
                                    }

                                    // Row 5: Attainment Progress Bar + % readout
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 3
                                        RowLayout {
                                            Layout.fillWidth: true
                                            Text {
                                                text: "Mức độ bám ngưỡng"
                                                color: root.themeMuted
                                                font.family: studio.sansFont
                                                font.pixelSize: Math.max(7.5, Math.round(8.5 * root.sc))
                                            }
                                            Item { Layout.fillWidth: true }
                                            Text {
                                                text: Math.round(parent.parent.parent.parent.progVal) + "%"
                                                color: root.ragColor(modelData.rag)
                                                font.family: studio.monoFont
                                                font.pixelSize: Math.max(7.5, Math.round(8.8 * root.sc))
                                                font.weight: Font.Bold
                                            }
                                        }
                                        Rectangle {
                                            Layout.fillWidth: true
                                            height: 5
                                            radius: 2.5
                                            color: root.themeSurfaceAlt
                                            Rectangle {
                                                width: parent.width * (parent.parent.parent.parent.progVal / 100.0)
                                                height: parent.height
                                                radius: 2.5
                                                color: root.ragColor(modelData.rag)
                                            }
                                        }
                                    }

                                    Rectangle { Layout.fillWidth: true; height: 1; color: root.themeBorder }

                                    // Row 6: Root-cause / Context Explanation (answers "Why?")
                                    Text {
                                        Layout.fillWidth: true
                                        Layout.minimumHeight: Math.round(34 * root.sc)
                                        text: modelData.reason || "Theo dõi sát độ lệch so với ngưỡng mục tiêu kỳ này."
                                        color: root.themeText
                                        opacity: 0.85
                                        font.family: studio.sansFont
                                        font.pixelSize: Math.max(8.5, Math.round(10.2 * root.sc))
                                        wrapMode: Text.WordWrap
                                        elide: Text.ElideRight
                                        maximumLineCount: 3
                                        lineHeight: 1.3
                                    }
                                }
                            }
                        }
                    }

                    // Bottom Action Strip
                    Rectangle {
                        visible: (slideData.bullets || []).length > 0
                        Layout.fillWidth: true
                        implicitHeight: Math.round(34 * root.sc)
                        radius: 5
                        color: root.themeSurfaceAlt
                        border.width: 1
                        border.color: root.themeBorder
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; spacing: 8
                            Rectangle { width: 6; height: 6; radius: 3; color: root.themeAccent }
                            Text {
                                Layout.fillWidth: true
                                text: (slideData.bullets || [])[0] || ""
                                color: root.themeText
                                font.family: studio.sansFont
                                font.pixelSize: Math.max(9, Math.round(10.5 * root.sc))
                                font.weight: Font.Medium
                                elide: Text.ElideRight
                            }
                        }
                    }
                }

                // ---------- B. CHART LAYOUT (BIỂU ĐỒ + NHÃN TRỰC TIẾP + ĐƯỜNG MỤC TIÊU + ANNOTATION + INSIGHT RAIL) ----------
                RowLayout {
                    visible: String(slideData.layout || "") === "chart"
                    anchors.fill: parent
                    spacing: Math.round(10 * root.sc)

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: 66
                        radius: root.themeCornerRadius
                        color: root.themeSurface
                        border.width: 1
                        border.color: root.themeBorder

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: Math.round(10 * root.sc)
                            spacing: Math.round(6 * root.sc)

                            // Annotation Callout Banner (answers what changed & why)
                            Rectangle {
                                visible: Boolean(slideData.chart && slideData.chart.annotation)
                                Layout.fillWidth: true
                                implicitHeight: annTxt.implicitHeight + 10
                                radius: 4
                                color: DesignTokens.withAlpha(root.themeAccent, root.themeIsLight ? 0.10 : 0.14)
                                border.width: 1
                                border.color: DesignTokens.withAlpha(root.themeAccent, 0.35)
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 8; anchors.rightMargin: 8; spacing: 6
                                    Rectangle { width: 6; height: 6; radius: 3; color: root.themeAccent }
                                    Text {
                                        id: annTxt
                                        Layout.fillWidth: true
                                        text: (slideData.chart && slideData.chart.annotation) || ""
                                        color: root.themeText
                                        font.family: studio.sansFont
                                        font.pixelSize: Math.max(8.5, Math.round(10 * root.sc))
                                        font.weight: Font.Medium
                                        elide: Text.ElideRight
                                    }
                                }
                            }

                            Canvas {
                                id: chartCanvas
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                property var chartObj: slideData.chart || null
                                property var pal: root.themeChartPalette
                                property string accentHex: root.themeAccent
                                property string textHex: root.themeText
                                property string mutedHex: root.themeMuted
                                property string gridHex: root.themeBorder
                                property string surfHex: root.themeSurface
                                property string sansF: root.themeFont
                                property string monoF: root.themeMonoFont

                                onChartObjChanged: requestPaint()
                                onPalChanged: requestPaint()
                                onAccentHexChanged: requestPaint()
                                onTextHexChanged: requestPaint()
                                onMutedHexChanged: requestPaint()
                                onGridHexChanged: requestPaint()
                                onSurfHexChanged: requestPaint()
                                onSansFChanged: requestPaint()
                                onWidthChanged: requestPaint()
                                onHeightChanged: requestPaint()

                                onPaint: {
                                    var ctx = getContext("2d")
                                    ctx.reset()
                                    var ch = chartObj
                                    if (!ch || !ch.categories || !ch.series || ch.series.length === 0) {
                                        ctx.fillStyle = mutedHex
                                        ctx.font = '11px "' + sansF + '"'
                                        ctx.fillText("Chưa có dữ liệu biểu đồ", 12, 24)
                                        return
                                    }
                                    var w = width
                                    var h = height
                                    var ctype = String(ch.type || "column").toLowerCase()
                                    var cats = ch.categories
                                    var series = ch.series
                                    var palette = (pal && pal.length >= 3) ? pal : [accentHex, "#5B8DEF", "#2EB872", "#E5B43B", "#8B9CB3"]
                                    var unit = String(ch.unit || "")

                                    // Top title + inline legend (quote font families with spaces for Qt Canvas!)
                                    var qSans = '"' + sansF + '"'
                                    var qMono = '"' + monoF + '"'
                                    var topPad = 30
                                    var legendLeft = w - 4
                                    if (ctype !== "pie") {
                                        var lxPos = w - 4
                                        ctx.font = "500 9.5px " + qSans
                                        for (var lg = series.length - 1; lg >= 0; lg--) {
                                            var sName = String(series[lg].name || ("S" + (lg + 1))).slice(0, 16)
                                            var tw = ctx.measureText(sName).width
                                            lxPos -= tw
                                            ctx.fillStyle = mutedHex
                                            ctx.fillText(sName, lxPos, 12)
                                            lxPos -= 13
                                            ctx.fillStyle = palette[lg % palette.length]
                                            ctx.fillRect(lxPos, 4, 8, 8)
                                            lxPos -= 12
                                        }
                                        legendLeft = lxPos
                                    }
                                    if (ch.title) {
                                        ctx.fillStyle = textHex
                                        ctx.font = "600 11px " + qSans
                                        var rawTitle = String(ch.title)
                                        var maxTitleW = Math.max(120, legendLeft - 10)
                                        while (rawTitle.length > 12 && ctx.measureText(rawTitle).width > maxTitleW) {
                                            rawTitle = rawTitle.slice(0, -2) + "…"
                                        }
                                        ctx.fillText(rawTitle, 2, 12)
                                    }

                                    if (ctype === "pie") {
                                        var vals = series[0].values || []
                                        var sum = 0
                                        for (var i = 0; i < vals.length; i++) sum += Math.max(0, Number(vals[i]) || 0)
                                        if (sum <= 0) sum = 1
                                        var cx = w * 0.34
                                        var cy = topPad + (h - topPad) * 0.50
                                        var rad = Math.max(24, Math.min(w * 0.27, (h - topPad) * 0.42))
                                        var angle = -Math.PI / 2
                                        for (var p = 0; p < cats.length; p++) {
                                            var v = Math.max(0, Number(vals[p]) || 0)
                                            var sweep = (v / sum) * Math.PI * 2
                                            ctx.beginPath()
                                            ctx.moveTo(cx, cy)
                                            ctx.arc(cx, cy, rad, angle, angle + sweep)
                                            ctx.closePath()
                                            ctx.fillStyle = palette[p % palette.length]
                                            ctx.fill()

                                            angle += sweep
                                            var pct = Math.round((v / sum) * 100)
                                            var ly = topPad + 20 + p * 22
                                            ctx.fillStyle = palette[p % palette.length]
                                            ctx.fillRect(w * 0.64, ly - 8, 10, 10)
                                            ctx.fillStyle = textHex
                                            ctx.font = "500 10px " + qSans
                                            ctx.fillText(String(cats[p]).slice(0, 18), w * 0.64 + 16, ly)
                                            ctx.fillStyle = mutedHex
                                            ctx.font = "600 10px " + qMono
                                            ctx.fillText(v + unit + " (" + pct + "%)", w * 0.64 + 16, ly + 11)
                                        }
                                        ctx.beginPath()
                                        ctx.arc(cx, cy, rad * 0.48, 0, Math.PI * 2)
                                        ctx.fillStyle = root.themeSurface
                                        ctx.fill()
                                        return
                                    }

                                    var hasTarget = ch.target_value !== undefined && Number(ch.target_value) > 0
                                    var padL = 32, padR = hasTarget ? 78 : 14, padB = 24
                                    var plotW = Math.max(40, w - padL - padR)
                                    var plotH = Math.max(40, h - topPad - padB)
                                    var maxV = 1
                                    for (var s = 0; s < series.length; s++) {
                                        var sv = series[s].values || []
                                        for (var k = 0; k < sv.length; k++) {
                                            if (Number(sv[k]) > maxV) maxV = Number(sv[k])
                                        }
                                    }
                                    if (hasTarget && Number(ch.target_value) > maxV) maxV = Number(ch.target_value)
                                    maxV = maxV * 1.18

                                    // Horizontal subtle gridlines + Y-axis unit label
                                    ctx.strokeStyle = gridHex
                                    ctx.lineWidth = 1
                                    ctx.fillStyle = mutedHex
                                    ctx.font = "9px " + qMono
                                    for (var g = 0; g <= 4; g++) {
                                        var gy = topPad + plotH - (plotH * g / 4)
                                        ctx.beginPath()
                                        ctx.moveTo(padL, gy)
                                        ctx.lineTo(padL + plotW, gy)
                                        ctx.stroke()
                                        ctx.fillText(Math.round(maxV * g / 4).toString() + (g === 4 && unit ? unit : ""), 2, gy + 3)
                                    }

                                    // Draw bars/lines first, then target line, then value labels on top so labels are 100% crisp!
                                    var barLabels = []
                                    var stepW = plotW / Math.max(1, cats.length)
                                    if (ctype === "line") {
                                        for (var ls = 0; ls < series.length; ls++) {
                                            var lvals = series[ls].values || []
                                            ctx.strokeStyle = palette[ls % palette.length]
                                            ctx.fillStyle = palette[ls % palette.length]
                                            ctx.lineWidth = 2.4
                                            ctx.beginPath()
                                            for (var li = 0; li < cats.length; li++) {
                                                var lx = padL + stepW * li + stepW * 0.5
                                                var ly2 = topPad + plotH - ((Number(lvals[li]) || 0) / maxV) * plotH
                                                if (li === 0) ctx.moveTo(lx, ly2); else ctx.lineTo(lx, ly2)
                                            }
                                            ctx.stroke()
                                            for (var lj = 0; lj < cats.length; lj++) {
                                                var dv = Number(lvals[lj]) || 0
                                                var dx = padL + stepW * lj + stepW * 0.5
                                                var dy = topPad + plotH - (dv / maxV) * plotH
                                                ctx.beginPath(); ctx.arc(dx, dy, 3.6, 0, Math.PI * 2); ctx.fillStyle = palette[ls % palette.length]; ctx.fill()
                                                if (ls === 0) {
                                                    barLabels.push({ x: dx, y: dy - 8, txt: dv.toFixed(1) + unit, primary: true })
                                                }
                                            }
                                        }
                                    } else {
                                        var groupW = stepW * 0.66
                                        var barGap = 4
                                        var barW = Math.max(10, (groupW - barGap * (series.length - 1)) / Math.max(1, series.length))
                                        for (var ci = 0; ci < cats.length; ci++) {
                                            var gx = padL + stepW * ci + (stepW - groupW) / 2
                                            for (var bs = 0; bs < series.length; bs++) {
                                                var bv = Number((series[bs].values || [])[ci]) || 0
                                                var bh = Math.max(2, (bv / maxV) * plotH)
                                                var bx = gx + bs * (barW + barGap)
                                                var by = topPad + plotH - bh
                                                var barCol = palette[bs % palette.length]
                                                if (bs === 0 && hasTarget && bv < Number(ch.target_value) - 5) {
                                                    barCol = "#EF4444"
                                                }
                                                ctx.fillStyle = barCol
                                                ctx.fillRect(bx, by, barW, bh)
                                                var lbl = (Math.abs(bv - Math.round(bv)) < 0.05 ? Math.round(bv).toString() : bv.toFixed(1)) + unit
                                                barLabels.push({ x: bx + barW / 2, y: by - 5, txt: lbl, primary: bs === 0 })
                                            }
                                        }
                                    }

                                    // Dashed target benchmark line with right-margin pill
                                    if (hasTarget) {
                                        var ty = topPad + plotH - (Number(ch.target_value) / maxV) * plotH
                                        ctx.save()
                                        ctx.setLineDash([5, 4])
                                        ctx.strokeStyle = "#22C55E"
                                        ctx.lineWidth = 1.6
                                        ctx.beginPath()
                                        ctx.moveTo(padL, ty)
                                        ctx.lineTo(padL + plotW + 4, ty)
                                        ctx.stroke()
                                        ctx.restore()
                                        var tLbl = String(ch.target_label || ("KH " + ch.target_value + unit)).replace("Mục tiêu ", "KH ")
                                        ctx.font = "600 8.5px " + qMono
                                        var pillW = Math.min(72, ctx.measureText(tLbl).width + 10)
                                        ctx.fillStyle = root.themeIsLight ? "rgba(22,163,74,0.14)" : "rgba(34,197,94,0.18)"
                                        ctx.fillRect(padL + plotW + 5, ty - 8, pillW, 16)
                                        ctx.fillStyle = root.themeIsLight ? "#15803D" : "#4ADE80"
                                        ctx.fillText(tLbl, padL + plotW + 10, ty + 3)
                                    }

                                    // Draw crisp value labels on top of target line with subtle surface pill backdrop
                                    for (var bl = 0; bl < barLabels.length; bl++) {
                                        var item = barLabels[bl]
                                        ctx.font = (item.primary ? "700 " : "500 ") + "9px " + qMono
                                        var lw = ctx.measureText(item.txt).width
                                        ctx.fillStyle = root.themeSurface
                                        ctx.fillRect(item.x - lw / 2 - 2, item.y - 9, lw + 4, 11)
                                        ctx.fillStyle = item.primary ? textHex : mutedHex
                                        ctx.fillText(item.txt, item.x - lw / 2, item.y)
                                    }

                                    // X-axis category labels centered
                                    ctx.fillStyle = textHex
                                    ctx.font = "500 10px " + qSans
                                    for (var xi = 0; xi < cats.length; xi++) {
                                        var cText = String(cats[xi]).slice(0, 14)
                                        var cw2 = ctx.measureText(cText).width
                                        var tx = padL + stepW * xi + (stepW - cw2) / 2
                                        ctx.fillText(cText, tx, h - 6)
                                    }
                                }
                            }
                        }
                    }

                    // Structured Insight Rail (giàu bằng chứng, không còn hộp trống rỗng!)
                    Rectangle {
                        visible: (slideData.bullets || []).length > 0
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: 34
                        radius: root.themeCornerRadius
                        color: root.themeSurface
                        border.width: 1
                        border.color: root.themeBorder

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: Math.round(10 * root.sc)
                            spacing: Math.round(7 * root.sc)

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                Rectangle { width: 3; height: 13; radius: 1.5; color: root.themeAccent }
                                Text {
                                    text: "NHẬN ĐỊNH & HÀNH ĐỘNG"
                                    color: root.themeAccent
                                    font.family: studio.sansFont
                                    font.pixelSize: Math.max(8.5, Math.round(9.5 * root.sc))
                                    font.weight: Font.Bold
                                    font.letterSpacing: 0.6
                                }
                            }

                            Repeater {
                                model: (slideData.bullets || []).slice(0, 4)
                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Layout.maximumHeight: Math.round(76 * root.sc)
                                    radius: 5
                                    color: root.themeSurfaceAlt
                                    border.width: 1
                                    border.color: root.themeBorder
                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.margins: Math.round(7 * root.sc)
                                        spacing: 7
                                        Rectangle {
                                            width: 16; height: 16; radius: 4
                                            Layout.alignment: Qt.AlignTop
                                            color: DesignTokens.withAlpha(root.themeAccent, root.themeIsLight ? 0.14 : 0.2)
                                            Text {
                                                anchors.centerIn: parent
                                                text: String(index + 1)
                                                color: root.themeAccent
                                                font.family: studio.monoFont
                                                font.pixelSize: 9; font.weight: Font.Bold
                                            }
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            Layout.alignment: Qt.AlignTop
                                            text: String(modelData)
                                            color: root.themeText
                                            font.family: studio.sansFont
                                            font.pixelSize: Math.max(8.5, Math.round(9.8 * root.sc))
                                            wrapMode: Text.WordWrap
                                            elide: Text.ElideRight
                                            maximumLineCount: 4
                                            lineHeight: 1.25
                                        }
                                    }
                                }
                            }
                            Item { Layout.fillHeight: true }
                        }
                    }
                }

                // ---------- C. TABLE & RISK-ACTION LAYOUT (MẬT ĐỘ CAO, KHÔNG HÀNG RỖNG DỌC, SUMMARY STRIP + TAKEAWAY CARDS) ----------
                ColumnLayout {
                    id: tableLayoutRoot
                    visible: String(slideData.layout || "") === "table" || String(slideData.layout || "") === "risk-action"
                    anchors.fill: parent
                    spacing: Math.round(8 * root.sc)

                    property bool isRiskMode: String(slideData.layout || "") === "risk-action" && (slideData.risks || []).length > 0
                    property var tblHeaders: {
                        if (isRiskMode) return ["Rủi ro / Vấn đề", "Tác động", "Mức", "Hành động khắc phục", "Owner", "Hạn"]
                        return (slideData.table && slideData.table.headers) ? slideData.table.headers : []
                    }
                    property var tblRows: {
                        if (isRiskMode) {
                            return slideData.risks.slice(0, 7).map(function(r) {
                                return [r.risk || "", r.impact || "", root.ragLabel(r.rag), r.action || "", r.owner || "", r.deadline || ""]
                            })
                        }
                        return (slideData.table && slideData.table.rows) ? slideData.table.rows.slice(0, 8) : []
                    }
                    property var hlRows: (slideData.table && slideData.table.highlight_rows) ? slideData.table.highlight_rows : []

                    property int riskRedCount: {
                        var c = 0
                        var arr = slideData.risks || []
                        for (var i = 0; i < arr.length; i++) if (String(arr[i].rag || "").toLowerCase() === "red") c++
                        return c
                    }
                    property int riskAmberCount: {
                        var c = 0
                        var arr = slideData.risks || []
                        for (var i = 0; i < arr.length; i++) if (String(arr[i].rag || "").toLowerCase() === "amber") c++
                        return c
                    }
                    property int riskOwnerCount: {
                        var c = 0
                        var arr = slideData.risks || []
                        for (var i = 0; i < arr.length; i++) if (String(arr[i].owner || "").trim().length > 0) c++
                        return c
                    }
                    property var takeawayCards: {
                        var b = slideData.bullets || []
                        if (b.length > 0) return b.slice(0, 2)
                        if (isRiskMode) {
                            return [
                                "Cơ chế kiểm soát CAPA: Rà soát tiến độ sáng thứ Tư hằng tuần; hạng mục ĐỎ quá hạn >48h tự động leo thang.",
                                "Tiêu chí đóng rủi ro: Xác nhận chạy ổn định 72h liên tục sau khắc phục đạt ngưỡng OEE & PPM mục tiêu."
                            ]
                        }
                        return []
                    }

                    // Chiều cao hàng bảng gọn gàng, tối đa 48px*sc — không kéo rỗng dọc và không cắt hàng ở 900x600
                    property int tblHeaderH: Math.round(28 * root.sc)
                    property int tblRowH: {
                        var cnt = Math.max(1, tblRows.length)
                        var maxRowH = isRiskMode ? Math.round(48 * root.sc) : Math.round(48 * root.sc)
                        var minRowH = Math.round(22 * root.sc)
                        var summaryH = isRiskMode ? Math.round(54 * root.sc) : 0
                        var takeH = takeawayCards.length > 0 ? Math.round(68 * root.sc) : 0
                        var reserve = summaryH + takeH + Math.round(22 * root.sc)
                        var avail = Math.max(minRowH * cnt, tableLayoutRoot.height - tblHeaderH - reserve)
                        return Math.max(minRowH, Math.min(maxRowH, Math.floor(avail / cnt)))
                    }

                    function colWeight(colIdx, totalCols) {
                        if (isRiskMode) {
                            var w = [23, 21, 9, 25, 13, 9]
                            return colIdx < w.length ? w[colIdx] : 15
                        }
                        if (totalCols === 6) {
                            var wt = [18, 16, 15, 17, 16, 18]
                            return colIdx < wt.length ? wt[colIdx] : 16
                        }
                        return 100
                    }

                    // Dải tóm tắt phân bố rủi ro gọn trên đầu bảng (chỉ hiện cho risk-action, khóa chiều cao không kéo giãn)
                    RowLayout {
                        visible: tableLayoutRoot.isRiskMode
                        Layout.fillWidth: true
                        Layout.fillHeight: false
                        Layout.preferredHeight: Math.round(48 * root.sc)
                        Layout.maximumHeight: Math.round(52 * root.sc)
                        spacing: Math.round(8 * root.sc)

                        Repeater {
                            model: [
                                { k: "TỔNG RỦI RO", v: String((slideData.risks || []).length) + " hạng mục", c: root.themeAccent, bg: root.themeSurface },
                                { k: "MỨC ĐỎ (NGUY CƠ)", v: String(tableLayoutRoot.riskRedCount) + " ưu tiên nóng", c: root.ragColor("red"), bg: root.ragTint("red", root.themeIsLight) },
                                { k: "MỨC VÀNG (CẢNH BÁO)", v: String(tableLayoutRoot.riskAmberCount) + " cần theo dõi", c: root.ragColor("amber"), bg: root.ragTint("amber", root.themeIsLight) },
                                { k: "PHÂN CÔNG OWNER", v: tableLayoutRoot.riskOwnerCount + "/" + Math.max(1, (slideData.risks || []).length) + " đã giao chốt", c: root.ragColor("green"), bg: root.ragTint("green", root.themeIsLight) }
                            ]
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                radius: 5
                                color: modelData.bg
                                border.width: 1
                                border.color: root.themeBorder
                                Rectangle {
                                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
                                    width: 3; radius: 1.5; color: modelData.c
                                }
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 8; spacing: 6
                                    ColumnLayout {
                                        Layout.fillWidth: true; spacing: 1
                                        Text {
                                            text: modelData.k
                                            color: root.themeMuted
                                            font.family: studio.sansFont
                                            font.pixelSize: Math.max(7.5, Math.round(8.2 * root.sc))
                                            font.weight: Font.Bold
                                            font.letterSpacing: 0.4
                                            elide: Text.ElideRight
                                        }
                                        Text {
                                            text: modelData.v
                                            color: root.themeText
                                            font.family: studio.monoFont
                                            font.pixelSize: Math.max(9.5, Math.round(11.5 * root.sc))
                                            font.weight: Font.Bold
                                            elide: Text.ElideRight
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Khung bảng mật độ chặt (kích thước khớp số hàng thực, không kéo rỗng dọc)
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: false
                        Layout.preferredHeight: tableLayoutRoot.tblHeaderH + tableLayoutRoot.tblRows.length * tableLayoutRoot.tblRowH + 2
                        radius: 6
                        color: root.themeSurface
                        border.width: 1
                        border.color: root.themeBorder
                        clip: true

                        ColumnLayout {
                            anchors.fill: parent
                            spacing: 0

                            // Header row with exact column weight alignment
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: tableLayoutRoot.tblHeaderH
                                color: root.themeSurfaceAlt
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12; spacing: 14
                                    Repeater {
                                        model: tableLayoutRoot.tblHeaders
                                        Item {
                                            Layout.fillWidth: true
                                            Layout.fillHeight: true
                                            Layout.preferredWidth: tableLayoutRoot.colWeight(index, tableLayoutRoot.tblHeaders.length)
                                            Text {
                                                anchors.fill: parent
                                                verticalAlignment: Text.AlignVCenter
                                                horizontalAlignment: {
                                                    var rows = tableLayoutRoot.tblRows
                                                    if (rows && rows.length > 0 && index < rows[0].length && root.isNumericCell(rows[0][index]))
                                                        return Text.AlignRight
                                                    return Text.AlignLeft
                                                }
                                                text: String(modelData)
                                                color: index === 0 ? root.themeAccent : root.themeMuted
                                                font.family: studio.sansFont
                                                font.pixelSize: Math.max(8.5, Math.round(10.0 * root.sc))
                                                font.weight: Font.Bold
                                                elide: Text.ElideRight
                                            }
                                        }
                                    }
                                }
                                Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; height: 1; color: root.themeBorder }
                            }

                            // Data rows: chiều cao chặt gọn, dễ quét theo hàng ngang
                            Repeater {
                                model: tableLayoutRoot.tblRows
                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: tableLayoutRoot.tblRowH
                                    property int rowIdx: index
                                    property bool isHl: {
                                        var hl = tableLayoutRoot.hlRows
                                        if (hl && hl.indexOf(rowIdx) >= 0) return true
                                        for (var k = 0; k < modelData.length; k++) {
                                            if (String(modelData[k]).toUpperCase() === "NGUY CƠ" || String(modelData[k]).toUpperCase() === "RED") return true
                                        }
                                        return false
                                    }
                                    color: isHl
                                           ? Qt.rgba(0.94, 0.27, 0.27, root.themeIsLight ? 0.08 : 0.11)
                                           : (rowIdx % 2 === 0 ? root.themeSurface : root.themeSurfaceAlt)

                                    Rectangle {
                                        visible: parent.isHl
                                        anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
                                        width: 3; color: root.ragColor("red")
                                    }

                                    RowLayout {
                                        anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12; spacing: 14
                                        Repeater {
                                            model: modelData
                                            Item {
                                                Layout.fillWidth: true
                                                Layout.fillHeight: true
                                                Layout.preferredWidth: tableLayoutRoot.colWeight(index, tableLayoutRoot.tblHeaders.length)
                                                property string cellStr: String(modelData)
                                                property bool isSt: root.isStatusCell(cellStr)
                                                property bool isNum: root.isNumericCell(cellStr)

                                                // Status pill badge
                                                Rectangle {
                                                    visible: parent.isSt
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    height: Math.round(20 * root.sc)
                                                    radius: 4
                                                    implicitWidth: stLbl.implicitWidth + 12
                                                    color: root.ragTint(root.statusRag(parent.cellStr), root.themeIsLight)
                                                    Text {
                                                        id: stLbl; anchors.centerIn: parent
                                                        text: parent.parent.cellStr
                                                        color: root.ragColor(root.statusRag(parent.parent.cellStr))
                                                        font.family: studio.monoFont
                                                        font.pixelSize: Math.max(7.5, Math.round(8.6 * root.sc))
                                                        font.weight: Font.Bold
                                                    }
                                                }

                                                Text {
                                                    visible: !parent.isSt
                                                    anchors.fill: parent
                                                    verticalAlignment: Text.AlignVCenter
                                                    horizontalAlignment: parent.isNum ? Text.AlignRight : Text.AlignLeft
                                                    text: parent.cellStr
                                                    color: root.themeText
                                                    font.family: parent.isNum ? studio.monoFont : studio.sansFont
                                                    font.pixelSize: Math.max(8.5, Math.round(10.2 * root.sc))
                                                    font.weight: index === 0 ? Font.DemiBold : Font.Normal
                                                    wrapMode: parent.isNum ? Text.NoWrap : Text.WordWrap
                                                    maximumLineCount: 2
                                                    lineHeight: 1.18
                                                    elide: Text.ElideRight
                                                }
                                            }
                                        }
                                    }

                                    Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; height: 1; color: root.themeBorder; opacity: 0.6 }
                                }
                            }
                        }
                    }

                    // Dải thẻ nhận định & kiểm soát CAPA 2 cột phía dưới bảng (cân đối chiều dọc, giàu thông tin)
                    RowLayout {
                        visible: tableLayoutRoot.takeawayCards.length > 0
                        Layout.fillWidth: true
                        Layout.fillHeight: false
                        Layout.preferredHeight: Math.round(62 * root.sc)
                        Layout.maximumHeight: Math.round(78 * root.sc)
                        spacing: Math.round(8 * root.sc)

                        Repeater {
                            model: tableLayoutRoot.takeawayCards
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                radius: 5
                                color: root.themeSurfaceAlt
                                border.width: 1; border.color: root.themeBorder
                                RowLayout {
                                    anchors.fill: parent; anchors.margins: Math.round(9 * root.sc); spacing: 8
                                    Rectangle {
                                        width: 18; height: 18; radius: 4; Layout.alignment: Qt.AlignTop
                                        color: DesignTokens.withAlpha(root.themeAccent, root.themeIsLight ? 0.14 : 0.2)
                                        Text {
                                            anchors.centerIn: parent
                                            text: "0" + (index + 1)
                                            color: root.themeAccent
                                            font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold
                                        }
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        Layout.alignment: Qt.AlignVCenter
                                        text: String(modelData)
                                        color: root.themeText
                                        font.family: studio.sansFont
                                        font.pixelSize: Math.max(8.5, Math.round(10.0 * root.sc))
                                        font.weight: Font.Medium
                                        wrapMode: Text.WordWrap
                                        maximumLineCount: 3
                                        lineHeight: 1.25
                                        elide: Text.ElideRight
                                    }
                                }
                            }
                        }
                    }

                    Item { Layout.fillHeight: true }
                }

                // ---------- D. PROCESS LAYOUT (CÁC BƯỚC + MŨI TÊN CHUYỂN + SLA) ----------
                ColumnLayout {
                    visible: String(slideData.layout || "") === "process"
                    anchors.fill: parent
                    spacing: Math.round(9 * root.sc)

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: Math.round(6 * root.sc)

                        Repeater {
                            model: (slideData.steps || []).slice(0, 5)
                            RowLayout {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                spacing: Math.round(6 * root.sc)

                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    radius: 6
                                    color: root.themeSurface
                                    border.width: 1; border.color: root.themeBorder
                                    clip: true

                                    Rectangle {
                                        anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                                        height: Math.round(28 * root.sc)
                                        color: root.themeSurfaceAlt
                                        Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 4; color: root.ragColor(modelData.rag) }
                                        RowLayout {
                                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 8
                                            Text {
                                                text: "BƯỚC " + (modelData.step || ("0" + (index + 1)))
                                                color: root.themeAccent
                                                font.family: studio.monoFont
                                                font.pixelSize: Math.max(8.5, Math.round(9.5 * root.sc))
                                                font.weight: Font.Bold
                                            }
                                            Item { Layout.fillWidth: true }
                                            Rectangle { width: 7; height: 7; radius: 3.5; color: root.ragColor(modelData.rag) }
                                        }
                                    }

                                    ColumnLayout {
                                        anchors.fill: parent
                                        anchors.topMargin: Math.round(36 * root.sc)
                                        anchors.margins: Math.round(10 * root.sc)
                                        spacing: 6
                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData.title || ""
                                            color: root.themeText
                                            font.family: studio.sansFont
                                            font.pixelSize: Math.max(10, Math.round(12 * root.sc))
                                            font.weight: Font.Bold
                                            wrapMode: Text.WordWrap
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData.detail || ""
                                            color: root.themeMuted
                                            font.family: studio.sansFont
                                            font.pixelSize: Math.max(9, Math.round(10.5 * root.sc))
                                            wrapMode: Text.WordWrap
                                            lineHeight: 1.3
                                        }
                                        Item { Layout.fillHeight: true }
                                    }
                                }

                                Text {
                                    visible: index < ((slideData.steps || []).slice(0, 5).length - 1)
                                    text: "→"
                                    color: root.themeAccent
                                    font.family: studio.monoFont
                                    font.pixelSize: Math.round(15 * root.sc)
                                    font.weight: Font.Bold
                                }
                            }
                        }
                    }

                    Rectangle {
                        visible: (slideData.bullets || []).length > 0
                        Layout.fillWidth: true
                        implicitHeight: Math.round(34 * root.sc)
                        radius: 5
                        color: root.themeSurfaceAlt
                        border.width: 1; border.color: root.themeBorder
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; spacing: 8
                            Rectangle { width: 6; height: 6; radius: 3; color: root.themeAccent }
                            Text {
                                Layout.fillWidth: true
                                text: (slideData.bullets || [])[0] || ""
                                color: root.themeText
                                font.family: studio.sansFont
                                font.pixelSize: Math.max(9, Math.round(10.5 * root.sc))
                                font.weight: Font.Medium
                                elide: Text.ElideRight
                            }
                        }
                    }
                }

                // ---------- E. TIMELINE LAYOUT (CĂN GIỮA TRỤC + THẺ MỐC CÂN ĐỐI + THANH GATE) ----------
                ColumnLayout {
                    visible: String(slideData.layout || "") === "timeline"
                    anchors.fill: parent
                    spacing: Math.round(12 * root.sc)

                    Item {
                        Layout.fillWidth: true
                        height: Math.round(54 * root.sc)
                        Rectangle {
                            anchors.bottom: parent.bottom; anchors.bottomMargin: 8
                            anchors.left: parent.left; anchors.right: parent.right
                            anchors.leftMargin: parent.width / Math.max(2, (slideData.milestones || slideData.steps || []).slice(0, 5).length * 2)
                            anchors.rightMargin: parent.width / Math.max(2, (slideData.milestones || slideData.steps || []).slice(0, 5).length * 2)
                            height: 3; radius: 1.5; color: root.themeBorder
                        }
                        RowLayout {
                            anchors.fill: parent
                            spacing: Math.round(10 * root.sc)
                            Repeater {
                                model: (slideData.milestones || slideData.steps || []).slice(0, 5)
                                Item {
                                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 100
                                    Rectangle {
                                        anchors.top: parent.top; anchors.horizontalCenter: parent.horizontalCenter
                                        height: Math.round(24 * root.sc)
                                        radius: 5
                                        implicitWidth: msDate.implicitWidth + 18
                                        color: root.themeSurfaceAlt
                                        border.width: 1; border.color: root.themeBorder
                                        Text {
                                            id: msDate; anchors.centerIn: parent
                                            text: modelData.date || modelData.step || ""
                                            color: root.themeAccent
                                            font.family: studio.monoFont
                                            font.pixelSize: Math.max(9, Math.round(10.5 * root.sc))
                                            font.weight: Font.Bold
                                        }
                                    }
                                    Rectangle {
                                        anchors.bottom: parent.bottom; anchors.bottomMargin: 2
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        width: 15; height: 15; radius: 7.5
                                        color: root.ragColor(modelData.rag)
                                        border.width: 2.5; border.color: root.themeBg
                                    }
                                }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: Math.round(10 * root.sc)
                        Repeater {
                            model: (slideData.milestones || slideData.steps || []).slice(0, 5)
                            Rectangle {
                                Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 100
                                radius: 6
                                color: root.themeSurface
                                border.width: 1; border.color: root.themeBorder
                                clip: true
                                Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 3.5; color: root.ragColor(modelData.rag) }
                                ColumnLayout {
                                    anchors.fill: parent; anchors.margins: Math.round(12 * root.sc); anchors.topMargin: Math.round(14 * root.sc); spacing: Math.round(10 * root.sc)
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Text {
                                            text: "GATE 0" + (index + 1)
                                            color: root.themeMuted; font.family: studio.monoFont
                                            font.pixelSize: Math.max(8, Math.round(9 * root.sc)); font.weight: Font.Bold
                                        }
                                        Item { Layout.fillWidth: true }
                                        Rectangle {
                                            height: Math.round(19 * root.sc); radius: 4
                                            implicitWidth: msRagLbl.implicitWidth + 12
                                            color: root.ragTint(modelData.rag, root.themeIsLight)
                                            Text {
                                                id: msRagLbl; anchors.centerIn: parent
                                                text: root.ragLabel(modelData.rag)
                                                color: root.ragColor(modelData.rag)
                                                font.family: studio.monoFont; font.pixelSize: Math.max(7.5, Math.round(8.5 * root.sc)); font.weight: Font.Bold
                                            }
                                        }
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.title || ""
                                        color: root.themeText; font.family: studio.sansFont
                                        font.pixelSize: Math.max(11, Math.round(13.5 * root.sc)); font.weight: Font.Bold; wrapMode: Text.WordWrap
                                    }
                                    Rectangle { Layout.fillWidth: true; height: 1; color: root.themeBorder }
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.detail || ""
                                        color: root.themeText; opacity: 0.88; font.family: studio.sansFont
                                        font.pixelSize: Math.max(9.5, Math.round(11.0 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.4
                                    }
                                    Item { Layout.fillHeight: true }
                                    // Thanh tiến độ & mức sẵn sàng Gate ở đáy thẻ
                                    ColumnLayout {
                                        Layout.fillWidth: true; spacing: 4
                                        RowLayout {
                                            Layout.fillWidth: true
                                            Text {
                                                text: "Mức sẵn sàng Gate"
                                                color: root.themeMuted; font.family: studio.sansFont
                                                font.pixelSize: Math.max(8, Math.round(8.8 * root.sc))
                                            }
                                            Item { Layout.fillWidth: true }
                                            Text {
                                                text: String(modelData.rag) === "green" ? "100%" : (String(modelData.rag) === "red" ? "35%" : "68%")
                                                color: root.ragColor(modelData.rag); font.family: studio.monoFont
                                                font.pixelSize: Math.max(8, Math.round(9.0 * root.sc)); font.weight: Font.Bold
                                            }
                                        }
                                        Rectangle {
                                            Layout.fillWidth: true; height: 5; radius: 2.5; color: root.themeSurfaceAlt
                                            Rectangle {
                                                width: parent.width * (String(modelData.rag) === "green" ? 1.0 : (String(modelData.rag) === "red" ? 0.35 : 0.68))
                                                height: parent.height; radius: 2.5; color: root.ragColor(modelData.rag)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Thanh mục tiêu nghiệm thu SAT ở đáy timeline
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: Math.round(34 * root.sc)
                        radius: 5
                        color: root.themeSurfaceAlt
                        border.width: 1; border.color: root.themeBorder
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12; spacing: 8
                            Rectangle { width: 6; height: 6; radius: 3; color: root.themeAccent }
                            Text {
                                Layout.fillWidth: true
                                text: (slideData.bullets && slideData.bullets.length > 0)
                                      ? slideData.bullets[0]
                                      : "Tiêu chí chốt Gate SAT: Đạt OEE ≥ 82.5% trong 72 giờ chạy liên tục và không phát sinh lỗi dừng giả cảm biến."
                                color: root.themeText; font.family: studio.sansFont
                                font.pixelSize: Math.max(9, Math.round(10.5 * root.sc)); font.weight: Font.Medium; elide: Text.ElideRight
                            }
                        }
                    }
                }

                // ---------- F. TWO-COL & COMPARISON LAYOUT ----------
                RowLayout {
                    visible: String(slideData.layout || "") === "two-col" || String(slideData.layout || "") === "comparison"
                    anchors.fill: parent
                    spacing: Math.round(10 * root.sc)

                    property bool isAsym6040: String(slideData.variant || "") === "asymmetric_60_40"

                    Repeater {
                        model: [
                            { title: slideData.left_title || "Hiện trạng / Trước", items: slideData.left_bullets || (slideData.bullets || []).slice(0, 3), accent: false, weight: parent.isAsym6040 ? 60 : 50 },
                            { title: slideData.right_title || "Giải pháp / Sau", items: slideData.right_bullets || (slideData.bullets || []).slice(3, 6), accent: true, weight: parent.isAsym6040 ? 40 : 50 }
                        ]
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            Layout.preferredWidth: modelData.weight
                            radius: 6
                            color: root.themeSurface
                            border.width: 1; border.color: modelData.accent ? DesignTokens.withAlpha(root.themeAccent, 0.45) : root.themeBorder
                            clip: true

                            ColumnLayout {
                                anchors.fill: parent; spacing: 0
                                Rectangle {
                                    Layout.fillWidth: true; height: Math.round(32 * root.sc)
                                    color: modelData.accent ? DesignTokens.withAlpha(root.themeAccent, root.themeIsLight ? 0.12 : 0.16) : root.themeSurfaceAlt
                                    Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 3; color: modelData.accent ? root.themeAccent : root.themeBorder }
                                    Text {
                                        anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12
                                        verticalAlignment: Text.AlignVCenter
                                        text: modelData.title
                                        color: modelData.accent ? root.themeAccent : root.themeText
                                        font.family: studio.sansFont
                                        font.pixelSize: Math.max(10, Math.round(11.5 * root.sc))
                                        font.weight: Font.Bold; elide: Text.ElideRight
                                    }
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true; Layout.fillHeight: true
                                    Layout.margins: Math.round(12 * root.sc); spacing: Math.round(9 * root.sc)
                                    Repeater {
                                        model: modelData.items
                                        Rectangle {
                                            Layout.fillWidth: true
                                            Layout.fillHeight: true
                                            Layout.maximumHeight: Math.round(92 * root.sc)
                                            radius: 5
                                            color: root.themeSurfaceAlt
                                            border.width: 1; border.color: root.themeBorder
                                            RowLayout {
                                                anchors.fill: parent; anchors.margins: Math.round(10 * root.sc); spacing: 10
                                                Rectangle {
                                                    width: 20; height: 20; radius: 5
                                                    color: DesignTokens.withAlpha(modelData.accent ? root.themeAccent : root.themeMuted, root.themeIsLight ? 0.14 : 0.2)
                                                    Text {
                                                        anchors.centerIn: parent
                                                        text: "0" + (index + 1)
                                                        color: modelData.accent ? root.themeAccent : root.themeMuted
                                                        font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold
                                                    }
                                                }
                                                Text {
                                                    id: colItemTxt
                                                    Layout.fillWidth: true
                                                    text: String(modelData)
                                                    color: root.themeText
                                                    font.family: studio.sansFont
                                                    font.pixelSize: Math.max(9.5, Math.round(11.5 * root.sc))
                                                    wrapMode: Text.WordWrap; lineHeight: 1.32
                                                }
                                            }
                                        }
                                    }
                                    Item { Layout.fillHeight: true; Layout.maximumHeight: 16 }
                                }
                            }
                        }
                    }
                }

                // ---------- G. IMAGE-CAPTION LAYOUT ----------
                RowLayout {
                    visible: String(slideData.layout || "") === "image-caption"
                    anchors.fill: parent
                    spacing: Math.round(10 * root.sc)
                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 58
                        radius: 6; color: root.themeSurfaceAlt
                        border.width: 1; border.color: root.themeBorder
                        ColumnLayout {
                            anchors.centerIn: parent; width: parent.width - 28; spacing: 8
                            IconGlyph { Layout.alignment: Qt.AlignHCenter; name: "image"; width: 28; height: 28; strokeColor: root.themeMuted }
                            Text {
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                                text: slideData.image_caption || "[KHUNG ẢNH / SƠ ĐỒ KỸ THUẬT HIỆN TRƯỜNG]"
                                color: root.themeMuted
                                font.family: studio.monoFont; font.pixelSize: Math.max(9, Math.round(10.5 * root.sc))
                            }
                        }
                    }
                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 42
                        radius: 6; color: root.themeSurface
                        border.width: 1; border.color: root.themeBorder
                        ColumnLayout {
                            anchors.fill: parent; anchors.margins: Math.round(10 * root.sc); spacing: 7
                            Text {
                                text: slideData.caption_title || "Thông số & Chú thích kỹ thuật"
                                color: root.themeAccent; font.family: studio.sansFont
                                font.pixelSize: Math.max(10, Math.round(11.5 * root.sc)); font.weight: Font.Bold
                            }
                            Repeater {
                                model: (slideData.bullets || []).slice(0, 5)
                                Rectangle {
                                    Layout.fillWidth: true; implicitHeight: icTxt.implicitHeight + 10; radius: 4; color: root.themeSurfaceAlt
                                    Text {
                                        id: icTxt; anchors.fill: parent; anchors.margins: 5
                                        text: "•  " + modelData
                                        color: root.themeText; font.family: studio.sansFont
                                        font.pixelSize: Math.max(8.5, Math.round(10 * root.sc)); wrapMode: Text.WordWrap
                                    }
                                }
                            }
                            Item { Layout.fillHeight: true }
                        }
                    }
                }

                // ---------- H. CODE LAYOUT (IDE-GRADE DARK CODE CARD + STRUCTURED EXPLANATION RAIL) ----------
                RowLayout {
                    visible: String(slideData.layout || "") === "code"
                    anchors.fill: parent
                    spacing: Math.round(10 * root.sc)

                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 60
                        color: "#0C1016"
                        border.width: 1; border.color: root.themeBorder
                        radius: 6; clip: true

                        ColumnLayout {
                            anchors.fill: parent; spacing: 0
                            Rectangle {
                                Layout.fillWidth: true; height: Math.round(28 * root.sc)
                                color: "#151B24"
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; spacing: 8
                                    IconGlyph { name: "code"; width: 13; height: 13; strokeColor: root.themeAccent }
                                    Text {
                                        Layout.fillWidth: true
                                        text: (slideData.code_block && slideData.code_block.filename) || "source_code"
                                        color: "#E2E8F0"
                                        font.family: studio.monoFont; font.pixelSize: Math.max(8.5, Math.round(10 * root.sc)); font.weight: Font.DemiBold
                                        elide: Text.ElideRight
                                    }
                                    Rectangle {
                                        height: 17; radius: 3; implicitWidth: langTag.implicitWidth + 10
                                        color: DesignTokens.withAlpha(root.themeAccent, 0.2)
                                        Text {
                                            id: langTag; anchors.centerIn: parent
                                            text: String((slideData.code_block && slideData.code_block.language) || "CODE").toUpperCase()
                                            color: root.themeAccent; font.family: studio.monoFont; font.pixelSize: 8; font.weight: Font.Bold
                                        }
                                    }
                                }
                                Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; height: 1; color: "#232C3A" }
                            }

                            // Code lines with clean line numbers gutter
                            ColumnLayout {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                Layout.margins: Math.round(10 * root.sc)
                                spacing: 2
                                Repeater {
                                    model: String((slideData.code_block && slideData.code_block.code) || slideData.code || "# Chưa có mã nguồn").split("\n").slice(0, 16)
                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 10
                                        Text {
                                            Layout.preferredWidth: 18
                                            horizontalAlignment: Text.AlignRight
                                            text: String(index + 1)
                                            color: "#4B586E"
                                            font.family: studio.monoFont
                                            font.pixelSize: Math.max(8, Math.round(9.5 * root.sc))
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData
                                            color: {
                                                var t = String(modelData).trim()
                                                if (t.startsWith("#") || t.startsWith("\"\"\"") || t.startsWith("//")) return "#7F91A8"
                                                if (t.startsWith("def ") || t.startsWith("class ") || t.startsWith("return ") || t.startsWith("if ")) return "#93C5FD"
                                                return "#E2E8F0"
                                            }
                                            font.family: studio.monoFont
                                            font.pixelSize: Math.max(8.5, Math.round(9.8 * root.sc))
                                            wrapMode: Text.NoWrap; elide: Text.ElideRight
                                        }
                                    }
                                }
                                Item { Layout.fillHeight: true }
                            }
                        }
                    }

                    Rectangle {
                        visible: (slideData.bullets || []).length > 0
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 40
                        color: root.themeSurface
                        border.width: 1; border.color: root.themeBorder
                        radius: 6
                        ColumnLayout {
                            anchors.fill: parent; anchors.margins: Math.round(10 * root.sc); spacing: Math.round(7 * root.sc)
                            RowLayout {
                                spacing: 6
                                Rectangle { width: 3; height: 13; radius: 1.5; color: root.themeAccent }
                                Text {
                                    text: slideData.right_title || "Tham số & Luồng xử lý"
                                    color: root.themeAccent
                                    font.family: studio.sansFont
                                    font.pixelSize: Math.max(9.5, Math.round(10.8 * root.sc)); font.weight: Font.Bold
                                }
                            }
                            Repeater {
                                model: (slideData.bullets || []).slice(0, 5)
                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Layout.maximumHeight: Math.round(72 * root.sc)
                                    radius: 5
                                    color: root.themeSurfaceAlt
                                    border.width: 1; border.color: root.themeBorder
                                    RowLayout {
                                        anchors.fill: parent; anchors.margins: 7; spacing: 7
                                        Rectangle {
                                            width: 16; height: 16; radius: 4; Layout.alignment: Qt.AlignTop
                                            color: DesignTokens.withAlpha(root.themeAccent, root.themeIsLight ? 0.14 : 0.2)
                                            Text { anchors.centerIn: parent; text: String(index + 1); color: root.themeAccent; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold }
                                        }
                                        Text {
                                            Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
                                            text: String(modelData)
                                            color: root.themeText; font.family: studio.sansFont
                                            font.pixelSize: Math.max(8.5, Math.round(9.8 * root.sc))
                                            wrapMode: Text.WordWrap; lineHeight: 1.25
                                        }
                                    }
                                }
                            }
                            Item { Layout.fillHeight: true }
                        }
                    }
                }

                // ---------- I. AGENDA (2x2 NUMBERED CHAPTER CARDS) / CONCLUSION (HORIZON CARDS) / APPENDIX ----------
                GridLayout {
                    visible: String(slideData.layout || "agenda") === "agenda"
                    anchors.fill: parent
                    columns: 2
                    columnSpacing: Math.round(10 * root.sc)
                    rowSpacing: Math.round(10 * root.sc)

                    Repeater {
                        model: (slideData.bullets || []).slice(0, 6)
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            radius: 6
                            color: root.themeSurface
                            border.width: 1; border.color: root.themeBorder
                            RowLayout {
                                anchors.fill: parent; anchors.margins: Math.round(12 * root.sc); spacing: 12
                                Rectangle {
                                    width: Math.round(34 * root.sc); height: Math.round(34 * root.sc); radius: 6
                                    color: DesignTokens.withAlpha(root.themeAccent, root.themeIsLight ? 0.12 : 0.18)
                                    border.width: 1; border.color: DesignTokens.withAlpha(root.themeAccent, 0.4)
                                    Text {
                                        anchors.centerIn: parent
                                        text: "0" + (index + 1)
                                        color: root.themeAccent; font.family: studio.monoFont
                                        font.pixelSize: Math.max(11, Math.round(13 * root.sc)); font.weight: Font.Bold
                                    }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: String(modelData).replace(/^0?\d+\s*[·.\-:]\s*/, "")
                                    color: root.themeText; font.family: studio.sansFont
                                    font.pixelSize: Math.max(9.5, Math.round(11 * root.sc))
                                    wrapMode: Text.WordWrap; lineHeight: 1.3
                                }
                            }
                        }
                    }
                }

                RowLayout {
                    visible: String(slideData.layout || "") === "conclusion"
                    anchors.fill: parent
                    spacing: Math.round(10 * root.sc)

                    Repeater {
                        model: (slideData.bullets || []).slice(0, 4)
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            radius: 6; color: root.themeSurface
                            border.width: 1; border.color: root.themeBorder; clip: true
                            Rectangle {
                                anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                                height: 3; color: index === 0 ? "#EF4444" : (index === 1 ? root.themeAccent : "#22C55E")
                            }
                            ColumnLayout {
                                anchors.fill: parent; anchors.margins: Math.round(12 * root.sc); spacing: 8
                                Rectangle {
                                    height: 20; radius: 4; implicitWidth: hTag.implicitWidth + 12
                                    color: root.themeSurfaceAlt
                                    Text {
                                        id: hTag; anchors.centerIn: parent
                                        text: index === 0 ? "ƯU TIÊN 7 NGÀY" : (index === 1 ? "MỐC 14 NGÀY" : (index === 2 ? "MỐC 30 NGÀY" : "LƯU Ý"))
                                        color: root.themeAccent; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold
                                    }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: String(modelData)
                                    color: root.themeText; font.family: studio.sansFont
                                    font.pixelSize: Math.max(9.5, Math.round(11 * root.sc))
                                    wrapMode: Text.WordWrap; lineHeight: 1.35
                                }
                                Item { Layout.fillHeight: true }
                            }
                        }
                    }
                }

                Rectangle {
                    visible: String(slideData.layout || "") === "appendix"
                    anchors.fill: parent
                    radius: 6; color: root.themeSurface
                    border.width: 1; border.color: root.themeBorder
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: Math.round(12 * root.sc); spacing: Math.round(6 * root.sc)
                        Repeater {
                            model: (slideData.bullets || []).slice(0, 8)
                            Rectangle {
                                Layout.fillWidth: true; implicitHeight: apTxt.implicitHeight + 10; radius: 4; color: root.themeSurfaceAlt
                                Text {
                                    id: apTxt; anchors.fill: parent; anchors.margins: 5
                                    text: "▪  " + modelData
                                    color: root.themeText; font.family: studio.monoFont
                                    font.pixelSize: Math.max(8.5, Math.round(9.5 * root.sc)); wrapMode: Text.WordWrap
                                }
                            }
                        }
                        Item { Layout.fillHeight: true }
                    }
                }
            }

            // ==================== RICH FOOTER ====================
            Rectangle { Layout.fillWidth: true; height: 1; color: root.themeBorder; opacity: 0.7 }
            RowLayout {
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    text: slideData.source || "Industrial Report Studio"
                    color: root.themeMuted
                    font.family: studio.sansFont
                    font.pixelSize: Math.max(8, Math.round(9 * root.sc))
                    elide: Text.ElideRight
                }
                Text {
                    text: String(slideIndex + 1).padStart(2, "0") + " / " + String(Math.max(1, totalSlides)).padStart(2, "0")
                    color: root.themeMuted
                    font.family: studio.monoFont
                    font.pixelSize: Math.max(8, Math.round(9.5 * root.sc))
                    font.weight: Font.Bold
                }
            }
        }
    }
}
