import QtQuick
import QtQuick.Layouts

// Trình xem trước Slide 6 Hệ Thiết Kế (Editorial · Data Journalism · Swiss · Blueprint · Glass · Duotone) — đồng nhất với PPTX Native Renderer
Item {
    id: root
    property var slideData: ({})
    property var slideTheme: ({})
    property int slideIndex: 0
    property int totalSlides: 1
    property bool isProcessing: false
    property string slideSizeKey: "16:9"
    property real slideAspectRatio: 0

    // Đổi font/cỡ/theme: slideData mới phải vẽ lại canvas ngay, không chờ
    // onSceneChanged (var lồng nhau có thể không phát tín hiệu đổi).
    // Canvas: family chưa cài trên máy -> Qt bỏ cả cỡ chữ (rơi về 10px).
    // Máy Windows có đủ font an toàn nên dùng đúng mặt chữ; máy thiếu thì
    // dùng font đóng gói gần nhất để cỡ/mặt chữ vẫn thay đổi đúng.
    function canvasFamily(f) {
        if (typeof studio !== "undefined" && studio && studio.previewCanvasFamily)
            return studio.previewCanvasFamily(String(f || "Calibri"))
        return "Be Vietnam Pro"
    }
    onSlideDataChanged: sceneCanvas.requestPaint()
    onSlideThemeChanged: sceneCanvas.requestPaint()
    onSlideSizeKeyChanged: sceneCanvas.requestPaint()
    onSlideAspectRatioChanged: sceneCanvas.requestPaint()

    function aspectRatio() {
        if (slideAspectRatio > 0) return slideAspectRatio
        if (slideSizeKey === "4:3") return 4.0 / 3.0
        if (slideSizeKey === "16:10") return 16.0 / 10.0
        if (slideSizeKey === "a4_landscape") return 11.693 / 8.268
        if (slideSizeKey === "a4_portrait") return 8.268 / 11.693
        return 16.0 / 9.0
    }

    function ragColor(rag) {
        var r = String(rag || "amber").toLowerCase()
        if (root.themeIsLight) {
            if (r === "green" || r === "đạt" || r === "đạt chuẩn" || r === "pass" || r === "ok") return "#147236"
            if (r === "red" || r === "nguy cơ" || r === "không đạt" || r === "fail" || r === "critical") return "#B91C1C"
            return "#8C5200"
        }
        if (r === "green" || r === "đạt" || r === "đạt chuẩn" || r === "pass" || r === "ok") return "#34D399"
        if (r === "red" || r === "nguy cơ" || r === "không đạt" || r === "fail" || r === "critical") return "#F87171"
        return "#FBBF24"
    }

    function ragLabel(rag) {
        var r = String(rag || "amber").toLowerCase()
        if (r === "green" || r === "đạt" || r === "pass" || r === "ok") return "ĐẠT"
        if (r === "red" || r === "nguy cơ" || r === "critical") return "NGUY CƠ"
        if (r === "không đạt" || r === "fail") return "KHÔNG ĐẠT"
        return "CẢNH BÁO"
    }

    function ragTint(rag, isLight) {
        var r = String(rag || "amber").toLowerCase()
        if (isLight) {
            if (r === "green" || r === "đạt" || r === "đạt chuẩn" || r === "pass" || r === "ok") return "#E5F6EC"
            if (r === "red" || r === "nguy cơ" || r === "không đạt" || r === "fail" || r === "critical") return "#FDE7E7"
            return "#FEF3D6"
        }
        var c = Qt.color(ragColor(rag))
        return Qt.rgba(c.r, c.g, c.b, 0.20)
    }

    function isNumericCell(val) {
        var s = String(val || "").trim()
        if (!s) return false
        return /^[\+\-±]?[0-9][0-9.,%\s±~–—\.\-]*(h|p|s|sp|ms|kWh|kW|kN|bar|°C|mm\/s|mm\/m|mm|µm|PPM|dB|Hz|V|A|ngày)?$/i.test(s)
    }

    function isStatusCell(val) {
        var u = String(val || "").trim().toUpperCase()
        return u === "NGUY CƠ" || u === "RED" || u === "CẢNH BÁO" || u === "AMBER" || u === "ĐẠT" || u === "ĐẠT CHUẨN" || u === "GREEN" || u === "PASS" || u === "KHÔNG ĐẠT" || u === "FAIL" || u === "ĐẠT CÓ ĐIỀU KIỆN"
    }

    function statusRag(val) {
        var u = String(val || "").trim().toUpperCase()
        if (u === "NGUY CƠ" || u === "RED" || u === "KHÔNG ĐẠT" || u === "FAIL" || u.indexOf("CAO") === 0) return "red"
        if (u === "ĐẠT" || u === "ĐẠT CHUẨN" || u === "GREEN" || u === "PASS" || u.indexOf("THẤP") === 0) return "green"
        return "amber"
    }

    function cardFill(useAlt) {
        var base = useAlt ? root.themeSurfaceAlt : root.themeSurface
        if (root.themeLang === "glass") {
            return DesignTokens.withAlpha(base, useAlt ? 0.78 : root.themeSurfaceAlpha)
        }
        return base
    }

    function cardBorder() {
        if (root.themeLang === "glass") return DesignTokens.withAlpha(root.themeBorder, 0.78)
        return root.themeBorder
    }

    function tableHeaderBg() {
        if (root.themeLang === "duotone") return root.themeAccent2
        if (root.themeLang === "swiss") return "#111317"
        if (root.themeLang === "blueprint") return "#173A68"
        if (root.themeLang === "data_journalism") return "#1B2538"
        if (root.themeLang === "glass") return DesignTokens.withAlpha("#1B3A4E", 0.88)
        return root.themeSurfaceAlt
    }

    function tableHeaderFg(colIdx) {
        if (root.themeLang === "duotone" || root.themeLang === "swiss") return "#FFFFFF"
        if (root.themeLang === "blueprint" || root.themeLang === "data_journalism" || root.themeLang === "glass") {
            return colIdx === 0 ? "#FFFFFF" : root.themeAccent
        }
        return colIdx === 0 ? root.themeAccent : root.themeText
    }

    property real targetRatio: aspectRatio()
    property real canvasW: Math.min(width - 12, (height - 12) * targetRatio)
    property real canvasH: canvasW / targetRatio
    property real sc: Math.max(0.46, Math.min(1.22, slideFrame.width / 820.0))
    property bool themeIsLight: Boolean(slideTheme.is_light)
    property string themeLang: (slideTheme && slideTheme.design_language)
                               ? String(slideTheme.design_language)
                               : (themeIsLight ? "editorial" : "data_journalism")
    property string themeBg: slideTheme.bg_color || "#F7F3EC"
    property string themeBgEnd: slideTheme.bg_gradient_end || themeBg
    property string themeSurface: slideTheme.surface_color || "#FDFBF7"
    property string themeSurfaceAlt: slideTheme.surface_alt_color || "#EDE6DA"
    property real themeSurfaceAlpha: (slideTheme && slideTheme.surface_alpha !== undefined)
                                     ? Math.max(0.35, Math.min(1.0, Number(slideTheme.surface_alpha)))
                                     : 1.0
    property string themeBorder: slideTheme.border_color || "#CFC5B4"
    property string themeText: slideTheme.text_color || "#171614"
    property string themeMuted: slideTheme.muted_color || "#534E46"
    property string themeAccent: slideTheme.accent_color || "#B5381A"
    property string themeAccent2: slideTheme.accent_secondary || themeAccent
    property string themeFont: (slideTheme && slideTheme.font_family)
                               ? root.canvasFamily(studio.resolvePreviewFont(String(slideTheme.font_family)))
                               : studio.sansFont
    property string themeTitleFont: (slideTheme && slideTheme.title_font_family)
                                    ? root.canvasFamily(studio.resolvePreviewFont(String(slideTheme.title_font_family)))
                                    : themeFont
    property string themeMonoFont: (slideTheme && slideTheme.mono_font)
                                   ? root.canvasFamily(studio.resolvePreviewFont(String(slideTheme.mono_font)))
                                   : studio.monoFont
    property int themeCornerRadius: (slideTheme && slideTheme.corner_radius !== undefined)
                                    ? Math.max(0, Math.min(16, Math.round(Number(slideTheme.corner_radius))))
                                    : 4
    property int effRadius: themeLang === "swiss" ? 0 : (themeLang === "glass" ? Math.round(13 * sc) : Math.round(themeCornerRadius * sc))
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
                                    : [themeAccent, themeAccent2, "#2EB872", "#E5B43B", "#8B9CB3"]
    property string currentLayout: String(slideData.layout || "agenda").toLowerCase()

    // Soft elevation shadow behind slide canvas
    Rectangle {
        width: slideFrame.width + 8
        height: slideFrame.height + 10
        anchors.centerIn: slideFrame
        anchors.verticalCenterOffset: 3
        radius: root.themeLang === "swiss" ? 0 : (root.effRadius + 3)
        color: studio.uiTheme === "dark" ? "#78000000" : "#220F172A"
    }

    Rectangle {
        id: slideFrame
        width: Math.max(220, root.canvasW)
        height: Math.max(130, root.canvasH)
        anchors.centerIn: parent
        color: root.themeBg
        border.width: root.isProcessing ? 2 : 1
        border.color: root.isProcessing ? root.themeAccent : root.themeBorder
        radius: root.themeLang === "swiss" ? 0 : Math.min(8, root.effRadius)
        clip: true

        Behavior on border.color { ColorAnimation { duration: DesignTokens.animHover } }

        // ==================== LỚP NỀN & HỌA TIẾT KIẾN TRÚC THEO 6 NGÔN NGỮ THIẾT KẾ ====================
        Canvas {
            id: motifCanvas
            anchors.fill: parent
            property string lang: root.themeLang
            property string cBg: root.themeBg
            property string cEnd: root.themeBgEnd
            property string cAcc: root.themeAccent
            property string cAcc2: root.themeAccent2
            property string cBdr: root.themeBorder
            property bool isCov: root.currentLayout === "cover"
            property real scaleFactor: root.sc
            onLangChanged: requestPaint()
            onCBgChanged: requestPaint()
            onCAccChanged: requestPaint()
            onIsCovChanged: requestPaint()
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()

            onPaint: {
                var ctx = getContext("2d")
                ctx.reset()
                var w = width, h = height

                if (lang === "glass") {
                    var grad = ctx.createLinearGradient(0, 0, w, h)
                    grad.addColorStop(0, cBg)
                    grad.addColorStop(1, cEnd)
                    ctx.fillStyle = grad
                    ctx.fillRect(0, 0, w, h)

                    var ca2 = Qt.color(cAcc2)
                    var r1 = ctx.createRadialGradient(w * 0.80, h * 0.14, 4, w * 0.80, h * 0.14, w * 0.42)
                    r1.addColorStop(0, Qt.rgba(ca2.r, ca2.g, ca2.b, 0.28))
                    r1.addColorStop(1, "transparent")
                    ctx.fillStyle = r1
                    ctx.fillRect(0, 0, w, h)

                    var ca1 = Qt.color(cAcc)
                    var r2 = ctx.createRadialGradient(w * 0.12, h * 0.86, 4, w * 0.12, h * 0.86, w * 0.36)
                    r2.addColorStop(0, Qt.rgba(ca1.r, ca1.g, ca1.b, 0.22))
                    r2.addColorStop(1, "transparent")
                    ctx.fillStyle = r2
                    ctx.fillRect(0, 0, w, h)
                } else if (lang === "data_journalism") {
                    var dgrad = ctx.createLinearGradient(0, 0, 0, h)
                    dgrad.addColorStop(0, cBg)
                    dgrad.addColorStop(1, cEnd)
                    ctx.fillStyle = dgrad
                    ctx.fillRect(0, 0, w, h)
                    if (!isCov) {
                        ctx.fillStyle = cAcc
                        ctx.fillRect(0, 0, w * 0.72, Math.max(3, 4 * scaleFactor))
                        ctx.fillStyle = cAcc2
                        ctx.fillRect(w * 0.72, 0, w * 0.28, Math.max(3, 4 * scaleFactor))
                    }
                } else if (lang === "blueprint") {
                    ctx.fillStyle = cBg
                    ctx.fillRect(0, 0, w, h)
                    var step = Math.max(24, Math.round(44 * scaleFactor))
                    ctx.strokeStyle = cBdr
                    ctx.globalAlpha = 0.24
                    ctx.lineWidth = 0.9
                    for (var x = step; x < w; x += step) {
                        ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke()
                    }
                    for (var y = step; y < h; y += step) {
                        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke()
                    }
                    ctx.globalAlpha = 0.60
                    var pad = Math.round(11 * scaleFactor)
                    ctx.strokeStyle = cBdr
                    ctx.lineWidth = 1
                    ctx.strokeRect(pad, pad, w - pad * 2, h - pad * 2)
                    // 4 góc ngắm CAD
                    ctx.globalAlpha = 1.0
                    ctx.strokeStyle = cAcc
                    ctx.lineWidth = 2
                    var tk = Math.round(14 * scaleFactor)
                    var corners = [[pad, pad, 1, 1], [w - pad, pad, -1, 1], [pad, h - pad, 1, -1], [w - pad, h - pad, -1, -1]]
                    for (var ci = 0; ci < corners.length; ci++) {
                        var cx = corners[ci][0], cy = corners[ci][1], dx = corners[ci][2], dy = corners[ci][3]
                        ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + dx * tk, cy); ctx.stroke()
                        ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx, cy + dy * tk); ctx.stroke()
                    }
                } else if (lang === "swiss" && !isCov) {
                    ctx.fillStyle = cAcc
                    ctx.fillRect(0, 0, Math.round(30 * scaleFactor), Math.round(10 * scaleFactor))
                    ctx.fillStyle = cAcc2
                    ctx.fillRect(Math.round(30 * scaleFactor), 0, w - Math.round(30 * scaleFactor), Math.max(2, Math.round(2.5 * scaleFactor)))
                } else if (lang === "duotone" && !isCov) {
                    var band = Math.max(7, Math.round(9 * scaleFactor))
                    ctx.fillStyle = cAcc2
                    ctx.fillRect(0, 0, band, h)
                    ctx.fillRect(band, 0, w - band, Math.max(2, Math.round(3 * scaleFactor)))
                    ctx.fillStyle = cAcc
                    ctx.fillRect(w - Math.round(84 * scaleFactor), 0, Math.round(84 * scaleFactor), Math.max(5, Math.round(7 * scaleFactor)))
                } else if (lang === "editorial" && !isCov) {
                    var em = Math.round(28 * scaleFactor)
                    var ey = Math.round(10 * scaleFactor)
                    ctx.fillStyle = cBdr
                    ctx.fillRect(em, ey, w - em * 2, 1)
                    ctx.fillStyle = cAcc
                    ctx.fillRect(em, ey, Math.round(72 * scaleFactor), 2.5)
                }
            }
        }

        // ==================== 1. COVER LAYOUT (6 KIỂU BÌA FULL-BLEED RIÊNG BIỆT) ====================
        Item {
            visible: root.currentLayout === "cover"
            anchors.fill: parent

            // ----- 1A. EDITORIAL COVER (TẠP CHÍ BẤT ĐỐI XỨNG + KHỐI MÀU SLATE-TEAL & SỐ Q4 SERIF LỚN) -----
            Item {
                visible: root.themeLang === "editorial"
                anchors.fill: parent

                Rectangle {
                    id: edRightPanel
                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right
                    width: parent.width * 0.36
                    color: root.themeAccent2

                    Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: Math.round(6 * root.sc); color: root.themeAccent }

                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: Math.round(26 * root.sc); spacing: Math.round(10 * root.sc)
                        Rectangle { Layout.fillWidth: true; height: 1; color: "#F7F3EC"; opacity: 0.45 }
                        Text {
                            text: "EDITION // 2026"
                            color: "#F7F3EC"; font.family: root.themeMonoFont
                            font.pixelSize: Math.max(8, Math.round(9.5 * root.sc)); font.weight: Font.Bold; font.letterSpacing: 1.2
                        }
                        Item { Layout.preferredHeight: Math.round(14 * root.sc) }
                        Text {
                            text: "Q4"
                            color: "#F7F3EC"; font.family: root.themeTitleFont
                            font.pixelSize: Math.round(76 * root.sc); font.weight: Font.Bold; font.letterSpacing: -2
                        }
                        Rectangle { width: Math.round(76 * root.sc); height: Math.round(4 * root.sc); color: root.themeAccent }
                        Text {
                            Layout.fillWidth: true
                            text: "BÁO CÁO ĐIỀU HÀNH\n& HIỆU SUẤT VẬN HÀNH"
                            color: "#EBE5DA"; font.family: root.themeFont
                            font.pixelSize: Math.max(9.5, Math.round(11.5 * root.sc)); font.weight: Font.DemiBold; lineHeight: 1.35
                        }
                        Item { Layout.fillHeight: true }
                        Text {
                            Layout.alignment: Qt.AlignRight
                            text: "01 / " + String(Math.max(1, totalSlides)).padStart(2, "0")
                            color: "#F7F3EC"; font.family: root.themeMonoFont
                            font.pixelSize: Math.max(8.5, Math.round(9.5 * root.sc)); font.weight: Font.Bold
                        }
                    }
                }

                ColumnLayout {
                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: edRightPanel.left
                    anchors.margins: Math.round(32 * root.sc)
                    spacing: Math.round(12 * root.sc)

                    Item {
                        Layout.fillWidth: true; height: 3
                        Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; height: 1; color: root.themeBorder }
                        Rectangle { width: Math.round(80 * root.sc); height: 3; color: root.themeAccent }
                    }
                    Text {
                        text: "INDUSTRIAL REPORT STUDIO  ·  BÁO CÁO ĐIỀU HÀNH"
                        color: root.themeAccent; font.family: root.themeMonoFont
                        font.pixelSize: Math.max(8, Math.round(9 * root.sc)); font.weight: Font.Bold; font.letterSpacing: 0.9
                    }
                    Text {
                        Layout.fillWidth: true; Layout.topMargin: Math.round(10 * root.sc)
                        text: slideData.title || "Báo cáo Vận hành & Cải tiến Công nghiệp"
                        color: root.themeText; font.family: root.themeTitleFont
                        font.pixelSize: Math.round(Math.max(20, Math.min(34, 30 * root.sc)))
                        font.weight: Font.Bold; wrapMode: Text.WordWrap; lineHeight: 1.14
                    }
                    Text {
                        visible: text.length > 0; Layout.fillWidth: true
                        text: slideData.conclusion || ""
                        color: root.themeMuted; font.family: root.themeFont
                        font.pixelSize: Math.round(Math.max(10.5, 12.5 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.38
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: root.themeBorder; Layout.topMargin: Math.round(8 * root.sc) }
                    GridLayout {
                        Layout.fillWidth: true; columns: 2; columnSpacing: Math.round(18 * root.sc); rowSpacing: Math.round(10 * root.sc)
                        Repeater {
                            model: (slideData.bullets || []).slice(0, 4)
                            Text {
                                Layout.fillWidth: true
                                text: String(modelData)
                                color: root.themeText; font.family: root.themeFont
                                font.pixelSize: Math.max(8.5, Math.round(9.8 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.3
                            }
                        }
                    }
                    Item { Layout.fillHeight: true }
                    Text {
                        Layout.fillWidth: true
                        text: slideData.source || "Industrial Report Studio"
                        color: root.themeMuted; font.family: root.themeFont
                        font.pixelSize: Math.max(8, Math.round(9 * root.sc)); elide: Text.ElideRight
                    }
                }
            }

            // ----- 1B. DATA JOURNALISM DARK COVER (BLOOMBERG TERMINAL + LIVE BARS) -----
            Item {
                visible: root.themeLang === "data_journalism"
                anchors.fill: parent

                Row {
                    anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: Math.round(6 * root.sc)
                    Rectangle { width: parent.width * 0.68; height: parent.height; color: root.themeAccent }
                    Rectangle { width: parent.width * 0.32; height: parent.height; color: root.themeAccent2 }
                }

                // Khối cột dữ liệu hình học bên phải
                Canvas {
                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right
                    width: parent.width * 0.36
                    property string acc1: root.themeAccent
                    property string acc2: root.themeAccent2
                    property string surfAlt: root.themeSurfaceAlt
                    property string bdr: root.themeBorder
                    property string monoF: root.themeMonoFont
                    onAcc1Changed: requestPaint()
                    onWidthChanged: requestPaint()
                    onPaint: {
                        var ctx = getContext("2d")
                        ctx.reset()
                        var w = width, h = height
                        var baseY = h * 0.78
                        var vals = [0.36, 0.54, 0.44, 0.74, 0.60, 0.88, 0.70]
                        var bw = (w - 56) / vals.length
                        ctx.strokeStyle = bdr; ctx.lineWidth = 1
                        for (var g = 0; g < 4; g++) {
                            var gy = baseY - (h * 0.52) * (g / 3)
                            ctx.beginPath(); ctx.moveTo(16, gy); ctx.lineTo(w - 20, gy); ctx.stroke()
                        }
                        for (var i = 0; i < vals.length; i++) {
                            var bh = vals[i] * h * 0.50
                            var bx = 20 + i * bw
                            ctx.fillStyle = (i === 5) ? acc1 : (i === 3 ? acc2 : surfAlt)
                            ctx.fillRect(bx, baseY - bh, bw * 0.72, bh)
                        }
                        var ty = baseY - h * 0.38
                        ctx.save(); ctx.setLineDash([5, 4]); ctx.strokeStyle = acc2; ctx.lineWidth = 1.6
                        ctx.beginPath(); ctx.moveTo(14, ty); ctx.lineTo(w - 18, ty); ctx.stroke(); ctx.restore()
                        ctx.fillStyle = acc2
                        ctx.font = '700 9px "' + monoF + '"'
                        ctx.fillText("LIVE TELEMETRY  ·  TARGET BENCHMARK", 20, baseY + 20)
                    }
                }

                ColumnLayout {
                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
                    width: parent.width * 0.62
                    anchors.margins: Math.round(32 * root.sc); anchors.topMargin: Math.round(34 * root.sc)
                    spacing: Math.round(12 * root.sc)

                    Text {
                        text: "DATA JOURNALISM BRIEF  //  INDUSTRIAL OPERATIONS"
                        color: root.themeAccent; font.family: root.themeMonoFont
                        font.pixelSize: Math.max(8, Math.round(9.2 * root.sc)); font.weight: Font.Bold; font.letterSpacing: 1.0
                    }
                    RowLayout {
                        Layout.fillWidth: true; spacing: Math.round(14 * root.sc)
                        Rectangle { width: Math.round(6 * root.sc); Layout.fillHeight: true; color: root.themeAccent }
                        Text {
                            Layout.fillWidth: true
                            text: slideData.title || "Báo cáo Vận hành & Cải tiến Công nghiệp"
                            color: root.themeText; font.family: root.themeTitleFont
                            font.pixelSize: Math.round(Math.max(19, Math.min(32, 29 * root.sc)))
                            font.weight: Font.Bold; wrapMode: Text.WordWrap; lineHeight: 1.15; font.letterSpacing: -0.4
                        }
                    }
                    Text {
                        visible: text.length > 0; Layout.fillWidth: true; Layout.leftMargin: Math.round(20 * root.sc)
                        text: slideData.conclusion || ""
                        color: root.themeMuted; font.family: root.themeFont
                        font.pixelSize: Math.round(Math.max(10.5, 12.2 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.35
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: root.themeBorder; Layout.topMargin: 6 }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: Math.round(7 * root.sc)
                        Repeater {
                            model: (slideData.bullets || []).slice(0, 4)
                            RowLayout {
                                Layout.fillWidth: true; spacing: 10
                                Text { text: "0" + (index + 1); color: root.themeAccent2; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.5, Math.round(9.5 * root.sc)); font.weight: Font.Bold }
                                Text { Layout.fillWidth: true; text: String(modelData); color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.8, Math.round(10 * root.sc)); elide: Text.ElideRight }
                            }
                        }
                    }
                    Item { Layout.fillHeight: true }
                    Text { text: slideData.source || "Industrial Report Studio"; color: root.themeMuted; font.family: root.themeFont; font.pixelSize: Math.max(8, Math.round(9 * root.sc)) }
                }
                Text {
                    anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: Math.round(24 * root.sc)
                    text: "01 / " + String(Math.max(1, totalSlides)).padStart(2, "0")
                    color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.5, Math.round(9.5 * root.sc)); font.weight: Font.Bold
                }
            }

            // ----- 1C. SWISS INDUSTRIAL COVER (KHỐI ĐỎ PHẲNG + SỐ 01 KHỔNG LỒ + LƯỚI ĐEN 0 RADIUS) -----
            Item {
                visible: root.themeLang === "swiss"
                anchors.fill: parent

                Item {
                    id: swissRightPanel
                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right
                    width: parent.width * 0.34
                    Rectangle {
                        anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                        height: parent.height * 0.72; color: root.themeAccent
                        Text {
                            anchors.left: parent.left; anchors.top: parent.top; anchors.margins: Math.round(22 * root.sc)
                            text: "01"; color: "#FFFFFF"; font.family: root.themeTitleFont
                            font.pixelSize: Math.round(86 * root.sc); font.weight: Font.Bold; font.letterSpacing: -3
                        }
                    }
                    Rectangle {
                        anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
                        height: parent.height * 0.28; color: "#111317"
                        Column {
                            anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter; anchors.leftMargin: Math.round(22 * root.sc); spacing: 4
                            Text { text: "SWISS INDUSTRIAL"; color: "#FFFFFF"; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.5, Math.round(10 * root.sc)); font.weight: Font.Bold }
                            Text { text: "SYSTEM REPORT · 2026"; color: "#CBD5E1"; font.family: root.themeMonoFont; font.pixelSize: Math.max(7.5, Math.round(8.8 * root.sc)) }
                        }
                        Text {
                            anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: Math.round(18 * root.sc)
                            text: "01 / " + String(Math.max(1, totalSlides)).padStart(2, "0")
                            color: "#FFFFFF"; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.5, Math.round(9.5 * root.sc)); font.weight: Font.Bold
                        }
                    }
                }

                ColumnLayout {
                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: swissRightPanel.left
                    anchors.margins: Math.round(32 * root.sc); spacing: Math.round(12 * root.sc)

                    Rectangle { Layout.fillWidth: true; height: Math.round(4 * root.sc); color: "#111317" }
                    Text {
                        text: "INDUSTRIAL REPORT STUDIO  /  SWISS GRID"
                        color: root.themeAccent; font.family: root.themeMonoFont
                        font.pixelSize: Math.max(8, Math.round(9.2 * root.sc)); font.weight: Font.Bold; font.letterSpacing: 1.0
                    }
                    Text {
                        Layout.fillWidth: true; Layout.topMargin: Math.round(6 * root.sc)
                        text: slideData.title || "Báo cáo Vận hành & Cải tiến Công nghiệp"
                        color: root.themeText; font.family: root.themeTitleFont
                        font.pixelSize: Math.round(Math.max(20, Math.min(34, 31 * root.sc)))
                        font.weight: Font.Bold; wrapMode: Text.WordWrap; lineHeight: 1.12; font.letterSpacing: -0.6
                    }
                    Rectangle { Layout.fillWidth: true; height: Math.round(2 * root.sc); color: "#111317" }
                    Text {
                        visible: text.length > 0; Layout.fillWidth: true
                        text: slideData.conclusion || ""
                        color: root.themeMuted; font.family: root.themeFont
                        font.pixelSize: Math.round(Math.max(10.5, 12.2 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.32
                    }
                    GridLayout {
                        Layout.fillWidth: true; columns: 2; columnSpacing: Math.round(16 * root.sc); rowSpacing: Math.round(10 * root.sc); Layout.topMargin: 6
                        Repeater {
                            model: (slideData.bullets || []).slice(0, 4)
                            RowLayout {
                                Layout.fillWidth: true; spacing: 8
                                Rectangle { width: 8; height: 8; Layout.alignment: Qt.AlignTop; Layout.topMargin: 3; color: index === 0 ? root.themeAccent : "#111317" }
                                Text { Layout.fillWidth: true; text: String(modelData); color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.5, Math.round(9.6 * root.sc)); wrapMode: Text.WordWrap }
                            }
                        }
                    }
                    Item { Layout.fillHeight: true }
                    Text { text: slideData.source || "Industrial Report Studio"; color: root.themeMuted; font.family: root.themeFont; font.pixelSize: Math.max(8, Math.round(9 * root.sc)) }
                }
            }

            // ----- 1D. BLUEPRINT TECHNICAL COVER (BẢN VẼ CAD + KHUNG KÍCH THƯỚC + TITLE BLOCK) -----
            Item {
                visible: root.themeLang === "blueprint"
                anchors.fill: parent

                ColumnLayout {
                    anchors.fill: parent; anchors.margins: Math.round(28 * root.sc); spacing: Math.round(10 * root.sc)

                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "◄───  13.33\" × 7.50\"  //  TECHNICAL ENGINEERING BRIEF  ───►"
                            color: root.themeAccent; font.family: root.themeMonoFont
                            font.pixelSize: Math.max(8, Math.round(9 * root.sc)); font.weight: Font.Bold
                        }
                        Item { Layout.fillWidth: true }
                        Text { text: "SHT 01 / " + String(Math.max(1, totalSlides)).padStart(2, "0"); color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(9 * root.sc)); font.weight: Font.Bold }
                    }
                    Rectangle { Layout.fillWidth: true; height: 1.5; color: root.themeAccent }

                    RowLayout {
                        Layout.fillWidth: true; Layout.fillHeight: true; spacing: Math.round(20 * root.sc)

                        ColumnLayout {
                            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 64; spacing: Math.round(10 * root.sc)
                            Text {
                                Layout.fillWidth: true; Layout.topMargin: Math.round(10 * root.sc)
                                text: slideData.title || "Báo cáo Kỹ thuật & Tự động hóa"
                                color: root.themeText; font.family: root.themeTitleFont
                                font.pixelSize: Math.round(Math.max(19, Math.min(31, 28 * root.sc)))
                                font.weight: Font.Bold; wrapMode: Text.WordWrap; lineHeight: 1.16
                            }
                            Text {
                                visible: text.length > 0; Layout.fillWidth: true
                                text: slideData.conclusion || ""
                                color: root.themeMuted; font.family: root.themeFont
                                font.pixelSize: Math.round(Math.max(10, 12 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.35
                            }
                            Item { Layout.preferredHeight: Math.round(8 * root.sc) }
                            Repeater {
                                model: (slideData.bullets || []).slice(0, 4)
                                RowLayout {
                                    Layout.fillWidth: true; spacing: 8
                                    Text { text: "[REF-0" + (index + 1) + "]"; color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(8.8 * root.sc)); font.weight: Font.Bold }
                                    Text { Layout.fillWidth: true; text: String(modelData); color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.5, Math.round(9.6 * root.sc)); elide: Text.ElideRight }
                                }
                            }
                            Item { Layout.fillHeight: true }
                            Text { text: slideData.source || "Industrial Report Studio"; color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(8.5 * root.sc)) }
                        }

                        // CAD Title Block góc dưới phải
                        ColumnLayout {
                            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 36
                            Item { Layout.fillHeight: true }
                            Rectangle {
                                Layout.fillWidth: true; implicitHeight: Math.round(138 * root.sc)
                                color: root.themeSurface; border.width: 1.5; border.color: root.themeAccent
                                ColumnLayout {
                                    anchors.fill: parent; anchors.margins: 1.5; spacing: 0
                                    Rectangle {
                                        Layout.fillWidth: true; height: Math.round(30 * root.sc); color: root.themeSurfaceAlt
                                        Text { anchors.fill: parent; anchors.leftMargin: 10; verticalAlignment: Text.AlignVCenter; text: "TECHNICAL TITLE BLOCK"; color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(9 * root.sc)); font.weight: Font.Bold }
                                        Rectangle { anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: root.themeAccent }
                                    }
                                    Column {
                                        Layout.fillWidth: true; Layout.margins: 10; spacing: 4
                                        Text { text: "DWG NO: IRS-2026-Q4"; color: root.themeText; font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(9 * root.sc)); font.weight: Font.DemiBold }
                                        Text { text: "SHEETS: " + String(Math.max(1, totalSlides)).padStart(2, "0") + "  //  SCALE 16:9"; color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: Math.max(7.5, Math.round(8.5 * root.sc)) }
                                    }
                                    Rectangle { Layout.fillWidth: true; height: 1; color: root.themeBorder }
                                    RowLayout {
                                        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 0
                                        Column {
                                            Layout.fillWidth: true; Layout.margins: 8; spacing: 2
                                            Text { text: "STATUS"; color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: 8 }
                                            Text { text: "APPROVED"; color: root.themeAccent2; font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(9 * root.sc)); font.weight: Font.Bold }
                                        }
                                        Rectangle { width: 1; Layout.fillHeight: true; color: root.themeBorder }
                                        Column {
                                            Layout.fillWidth: true; Layout.margins: 8; spacing: 2
                                            Text { text: "REV"; color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: 8 }
                                            Text { text: "2.0 / STD"; color: root.themeText; font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(9 * root.sc)); font.weight: Font.Bold }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // ----- 1E. MODERN GLASS COVER (LỚP KÍNH BÁN TRONG SUỐT CHỒNG CHIỀU SÂU, KHÔNG TÍM AI) -----
            Item {
                visible: root.themeLang === "glass"
                anchors.fill: parent

                // Bóng mềm sau lớp kính chính
                Rectangle {
                    x: Math.round(42 * root.sc); y: Math.round(46 * root.sc)
                    width: parent.width * 0.62; height: parent.height - Math.round(94 * root.sc)
                    radius: Math.round(15 * root.sc); color: "#55030910"
                }

                // Lớp kính chính
                Rectangle {
                    id: glassHeroCard
                    x: Math.round(34 * root.sc); y: Math.round(38 * root.sc)
                    width: parent.width * 0.62; height: parent.height - Math.round(94 * root.sc)
                    radius: Math.round(14 * root.sc)
                    color: root.cardFill(false)
                    border.width: 1.2; border.color: DesignTokens.withAlpha(root.themeBorder, 0.85)

                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: Math.round(24 * root.sc); spacing: Math.round(12 * root.sc)
                        Rectangle { width: Math.round(54 * root.sc); height: Math.round(5 * root.sc); radius: 3; color: root.themeAccent }
                        Text {
                            text: "INDUSTRIAL REPORT STUDIO  ·  MODERN GLASS"
                            color: root.themeAccent; font.family: root.themeMonoFont
                            font.pixelSize: Math.max(8, Math.round(9 * root.sc)); font.weight: Font.Bold; font.letterSpacing: 0.9
                        }
                        Text {
                            Layout.fillWidth: true
                            text: slideData.title || "Báo cáo Chiến lược & Cải tiến"
                            color: root.themeText; font.family: root.themeTitleFont
                            font.pixelSize: Math.round(Math.max(19, Math.min(30, 27 * root.sc)))
                            font.weight: Font.Bold; wrapMode: Text.WordWrap; lineHeight: 1.18
                        }
                        Text {
                            visible: text.length > 0; Layout.fillWidth: true
                            text: slideData.conclusion || ""
                            color: root.themeMuted; font.family: root.themeFont
                            font.pixelSize: Math.round(Math.max(10, 12 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.38
                        }
                        Item { Layout.fillHeight: true }
                    }
                }

                // 4 lớp kính phụ chồng nổi bên phải
                ColumnLayout {
                    x: glassHeroCard.x + glassHeroCard.width - Math.round(18 * root.sc)
                    y: Math.round(56 * root.sc)
                    width: parent.width - x - Math.round(28 * root.sc)
                    height: glassHeroCard.height - Math.round(34 * root.sc)
                    spacing: Math.round(9 * root.sc)

                    Repeater {
                        model: (slideData.bullets || []).slice(0, 4)
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            radius: Math.round(11 * root.sc)
                            color: DesignTokens.withAlpha(root.themeSurfaceAlt, 0.82)
                            border.width: 1; border.color: index === 0 ? DesignTokens.withAlpha(root.themeAccent, 0.78) : DesignTokens.withAlpha(root.themeBorder, 0.72)
                            ColumnLayout {
                                anchors.fill: parent; anchors.margins: Math.round(10 * root.sc); spacing: 3
                                Text { text: "0" + (index + 1); color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(8.8 * root.sc)); font.weight: Font.Bold }
                                Text { Layout.fillWidth: true; text: String(modelData); color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8, Math.round(9.4 * root.sc)); wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                            }
                        }
                    }
                }

                RowLayout {
                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                    anchors.margins: Math.round(24 * root.sc); anchors.bottomMargin: Math.round(14 * root.sc)
                    Text { Layout.fillWidth: true; text: slideData.source || "Industrial Report Studio"; color: root.themeMuted; font.family: root.themeFont; font.pixelSize: Math.max(8, Math.round(9 * root.sc)) }
                    Text { text: "01 / " + String(Math.max(1, totalSlides)).padStart(2, "0"); color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.5, Math.round(9.5 * root.sc)); font.weight: Font.Bold }
                }
            }

            // ----- 1F. DUOTONE MANUFACTURING COVER (POSTER IN ẤN XANH DẦU + CAM HÌNH HỌC LỚN) -----
            Item {
                visible: root.themeLang === "duotone"
                anchors.fill: parent

                Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: Math.round(14 * root.sc); color: root.themeAccent }

                Rectangle {
                    id: duoRightPanel
                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.right: parent.right
                    width: parent.width * 0.40; color: root.themeAccent2

                    Rectangle {
                        width: Math.round(Math.min(parent.width * 0.74, parent.height * 0.50))
                        height: width; radius: width / 2
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: parent.height * 0.14
                        color: root.themeAccent
                        Text {
                            anchors.centerIn: parent; text: "Q4"
                            color: "#FCF9F2"; font.family: root.themeTitleFont
                            font.pixelSize: Math.round(64 * root.sc); font.weight: Font.Bold
                        }
                    }
                    Rectangle {
                        anchors.left: parent.left; anchors.right: parent.right; anchors.margins: Math.round(26 * root.sc)
                        y: parent.height * 0.70; height: Math.round(4 * root.sc); color: "#F5F1E8"
                    }
                    Text {
                        anchors.left: parent.left; anchors.right: parent.right; anchors.margins: Math.round(26 * root.sc)
                        y: parent.height * 0.74
                        text: "DUOTONE PRODUCTION\nOPERATIONS DECK"
                        color: "#F5F1E8"; font.family: root.themeMonoFont
                        font.pixelSize: Math.max(8.5, Math.round(10 * root.sc)); font.weight: Font.Bold; lineHeight: 1.35
                    }
                    Text {
                        anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: Math.round(20 * root.sc)
                        text: "01 / " + String(Math.max(1, totalSlides)).padStart(2, "0")
                        color: "#F5F1E8"; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.5, Math.round(9.5 * root.sc)); font.weight: Font.Bold
                    }
                }

                ColumnLayout {
                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: duoRightPanel.left
                    anchors.leftMargin: Math.round(38 * root.sc); anchors.rightMargin: Math.round(28 * root.sc)
                    anchors.topMargin: Math.round(30 * root.sc); anchors.bottomMargin: Math.round(18 * root.sc)
                    spacing: Math.round(12 * root.sc)

                    Rectangle {
                        height: Math.round(28 * root.sc); implicitWidth: duoBadge.implicitWidth + 22; color: root.themeAccent2
                        Text { id: duoBadge; anchors.centerIn: parent; text: "OPERATIONS REPORT"; color: "#FFFFFF"; font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(9 * root.sc)); font.weight: Font.Bold }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: slideData.title || "Báo cáo Sản xuất & Chất lượng"
                        color: root.themeText; font.family: root.themeTitleFont
                        font.pixelSize: Math.round(Math.max(19, Math.min(33, 30 * root.sc)))
                        font.weight: Font.Bold; wrapMode: Text.WordWrap; lineHeight: 1.14
                    }
                    Text {
                        visible: text.length > 0; Layout.fillWidth: true
                        text: slideData.conclusion || ""
                        color: root.themeMuted; font.family: root.themeFont
                        font.pixelSize: Math.round(Math.max(10, 12.2 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.34
                    }
                    Rectangle { Layout.fillWidth: true; height: Math.round(3 * root.sc); color: root.themeAccent }
                    GridLayout {
                        Layout.fillWidth: true; columns: 2; columnSpacing: Math.round(14 * root.sc); rowSpacing: Math.round(8 * root.sc)
                        Repeater {
                            model: (slideData.bullets || []).slice(0, 4)
                            Text {
                                Layout.fillWidth: true; text: "▪  " + String(modelData)
                                color: root.themeText; font.family: root.themeFont
                                font.pixelSize: Math.max(8.5, Math.round(9.6 * root.sc)); wrapMode: Text.WordWrap
                            }
                        }
                    }
                    Item { Layout.fillHeight: true }
                    Text { text: slideData.source || "Industrial Report Studio"; color: root.themeMuted; font.family: root.themeFont; font.pixelSize: Math.max(8, Math.round(9 * root.sc)) }
                }
            }
        }

        // ==================== 2. CÁC SLIDE NỘI DUNG (13 ARCHETYPE × 6 NGÔN NGỮ THIẾT KẾ) ====================
        ColumnLayout {
            visible: root.currentLayout !== "cover"
            anchors.fill: parent
            anchors.topMargin: Math.round((root.themeLang === "blueprint" || root.themeLang === "editorial" ? 18 : 14) * root.sc)
            anchors.bottomMargin: Math.round((root.themeLang === "blueprint" ? 16 : 11) * root.sc)
            anchors.leftMargin: Math.round((root.themeLang === "duotone" ? 30 : 26) * root.sc)
            anchors.rightMargin: Math.round(26 * root.sc)
            spacing: Math.round(8 * root.sc)

            // Eyebrow + Action Title + Layout Badge
            ColumnLayout {
                Layout.fillWidth: true
                spacing: Math.round(2 * root.sc)

                Text {
                    Layout.fillWidth: true
                    text: {
                        var num = String(slideIndex + 1).padStart(2, "0")
                        var tot = String(Math.max(1, totalSlides)).padStart(2, "0")
                        var tag = String(slideData.layout || "AGENDA").toUpperCase()
                        if (root.themeLang === "blueprint") return "DWG // SHT " + num + "-" + tot + " // " + tag
                        if (root.themeLang === "swiss") return num + "  /  " + tag
                        if (root.themeLang === "data_journalism") return "DATA BRIEF  ·  " + tag + "  ·  " + num + "/" + tot
                        if (root.themeLang === "duotone") return "PHẦN " + num + "  //  " + tag
                        return "BÁO CÁO ĐIỀU HÀNH  ·  " + tag
                    }
                    color: (root.themeLang === "swiss" || root.themeLang === "blueprint" || root.themeLang === "duotone") ? root.themeAccent : root.themeMuted
                    font.family: (root.themeLang === "blueprint" || root.themeLang === "data_journalism" || root.themeLang === "swiss") ? root.themeMonoFont : root.themeFont
                    font.pixelSize: Math.max(7.5, Math.round(8.2 * root.sc))
                    font.weight: Font.Bold
                    font.letterSpacing: 0.8
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Text {
                        Layout.fillWidth: true
                        text: slideData.title || ("Slide " + (slideIndex + 1))
                        color: root.themeText
                        font.family: root.themeTitleFont
                        font.pixelSize: Math.round(Math.max(13, Math.min(23, 19.0 * root.sc * root.themeTitleScale)))
                        font.weight: Font.Bold
                        font.letterSpacing: root.themeLang === "editorial" ? -0.2 : -0.4
                        elide: Text.ElideRight
                    }
                    Rectangle {
                        color: root.themeLang === "swiss" ? "#111317" : (root.themeLang === "duotone" ? root.themeAccent : root.cardFill(true))
                        border.width: (root.themeLang === "swiss" || root.themeLang === "duotone") ? 0 : 1
                        border.color: root.cardBorder()
                        radius: root.themeLang === "swiss" ? 0 : Math.min(root.effRadius, 6)
                        implicitWidth: tagText.implicitWidth + 14
                        implicitHeight: Math.round(20 * root.sc)
                        Text {
                            id: tagText
                            anchors.centerIn: parent
                            text: String(slideData.layout || "AGENDA").toUpperCase()
                            color: (root.themeLang === "swiss" || root.themeLang === "duotone") ? "#FFFFFF" : root.themeAccent
                            font.family: root.themeMonoFont
                            font.pixelSize: Math.max(7.5, Math.round(8.8 * root.sc))
                            font.weight: Font.Bold
                        }
                    }
                }
            }

            // Header divider rule
            Item {
                Layout.fillWidth: true
                height: root.themeLang === "swiss" ? Math.round(3 * root.sc) : Math.round(1.5 * root.sc)
                Rectangle {
                    anchors.fill: parent
                    color: root.themeLang === "swiss" ? "#111317" : (root.themeLang === "duotone" ? root.themeAccent2 : (root.themeLang === "blueprint" ? root.themeAccent : root.themeBorder))
                    opacity: root.themeLang === "blueprint" ? 0.75 : 1.0
                }
                Rectangle {
                    visible: root.themeLang === "swiss"
                    width: Math.round(84 * root.sc); height: parent.height; color: root.themeAccent
                }
            }

            // Câu dẫn kết luận (Standfirst) — ÍT ĐÓNG KHUNG! Ẩn ở slide `conclusion` / `tech-conclusion` có verdict riêng
            Rectangle {
                visible: String(slideData.conclusion || "").length > 0 && root.currentLayout !== "conclusion" && !(root.currentLayout === "tech-conclusion" && slideData.tech_verdict && slideData.tech_verdict.summary)
                Layout.fillWidth: true
                implicitHeight: concText.implicitHeight + Math.round((root.themeLang === "glass" ? 12 : 6) * root.sc)
                radius: root.themeLang === "glass" ? Math.round(10 * root.sc) : 0
                color: root.themeLang === "glass" ? root.cardFill(false) : "transparent"
                border.width: root.themeLang === "glass" ? 1 : 0
                border.color: root.cardBorder()

                Rectangle {
                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
                    anchors.topMargin: root.themeLang === "glass" ? 6 : 2
                    anchors.bottomMargin: root.themeLang === "glass" ? 6 : 2
                    anchors.leftMargin: root.themeLang === "glass" ? 8 : 0
                    width: Math.max(3, Math.round(3.5 * root.sc))
                    radius: root.themeLang === "swiss" ? 0 : 1.5
                    color: root.themeAccent
                }
                Text {
                    id: concText
                    anchors.fill: parent
                    anchors.leftMargin: Math.round((root.themeLang === "glass" ? 18 : 11) * root.sc)
                    anchors.rightMargin: Math.round(8 * root.sc)
                    anchors.topMargin: Math.round((root.themeLang === "glass" ? 6 : 3) * root.sc)
                    anchors.bottomMargin: Math.round((root.themeLang === "glass" ? 6 : 3) * root.sc)
                    text: slideData.conclusion || ""
                    color: root.themeLang === "editorial" ? root.themeMuted : root.themeText
                    font.family: root.themeFont
                    font.pixelSize: Math.max(9.0, Math.round(11.3 * root.sc * root.themeFontScale))
                    font.weight: (root.themeLang === "data_journalism" || root.themeLang === "swiss") ? Font.DemiBold : Font.Medium
                    wrapMode: Text.WordWrap
                }
            }

            // ==================== VÙNG NỘI DUNG CHÍNH THEO TỪNG ARCHETYPE ====================
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true

                // ---------- A. KPI LAYOUT (HERO NUMBERS + SPARKLINE + PROGRESS + REASON — 6 PHONG CÁCH) ----------
                ColumnLayout {
                    visible: root.currentLayout === "kpi"
                    anchors.fill: parent
                    spacing: Math.round(10 * root.sc)

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: Math.round((root.themeLang === "editorial" ? 16 : (root.themeLang === "swiss" ? 8 : 11)) * root.sc)

                        Repeater {
                            model: (slideData.kpis || []).slice(0, 4)
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                radius: root.themeLang === "editorial" ? 0 : root.effRadius
                                color: root.themeLang === "editorial" ? "transparent" : root.cardFill(false)
                                border.width: root.themeLang === "editorial" ? 0 : 1
                                border.color: root.themeLang === "duotone" ? root.themeAccent2 : root.cardBorder()
                                clip: true

                                property color rCol: root.ragColor(modelData.rag)
                                property real progVal: modelData.progress !== undefined ? Math.max(0, Math.min(100, Number(modelData.progress))) : (String(modelData.rag) === "green" ? 96 : (String(modelData.rag) === "red" ? 64 : 84))

                                // Top bar / rule per design language
                                Rectangle {
                                    anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                                    anchors.leftMargin: root.themeLang === "glass" ? Math.round(12 * root.sc) : 0
                                    anchors.rightMargin: root.themeLang === "glass" ? Math.round(12 * root.sc) : 0
                                    height: root.themeLang === "duotone" || root.themeLang === "swiss" ? Math.round(6 * root.sc) : Math.round(3 * root.sc)
                                    color: (root.themeLang === "swiss" || root.themeLang === "duotone")
                                           ? (String(modelData.rag) === "red" ? root.themeAccent : root.themeAccent2)
                                           : parent.rCol
                                }

                                // Editorial vertical hairline divider (no boxed card!)
                                Rectangle {
                                    visible: root.themeLang === "editorial" && index > 0
                                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
                                    anchors.topMargin: 6; anchors.bottomMargin: 6; width: 1; color: root.themeBorder
                                }

                                // Blueprint corner L-tick
                                Rectangle { visible: root.themeLang === "blueprint"; width: 12; height: 2; color: root.themeAccent }
                                Rectangle { visible: root.themeLang === "blueprint"; width: 2; height: 12; color: root.themeAccent }

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.topMargin: Math.round(12 * root.sc)
                                    anchors.bottomMargin: Math.round(9 * root.sc)
                                    anchors.leftMargin: Math.round((root.themeLang === "editorial" ? (index > 0 ? 12 : 2) : 11) * root.sc)
                                    anchors.rightMargin: Math.round((root.themeLang === "editorial" ? 4 : 11) * root.sc)
                                    spacing: Math.round(6 * root.sc)

                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 4
                                        Text {
                                            Layout.fillWidth: true
                                            text: root.themeLang === "blueprint"
                                                  ? ("[0" + (index + 1) + "] " + String(modelData.label || "KPI")).toUpperCase()
                                                  : ((root.themeLang === "swiss" || root.themeLang === "data_journalism")
                                                     ? String(modelData.label || "KPI").toUpperCase()
                                                     : String(modelData.label || "KPI"))
                                            color: root.themeMuted
                                            font.family: root.themeLang === "blueprint" ? root.themeMonoFont : root.themeFont
                                            font.pixelSize: Math.max(8.5, Math.round(9.8 * root.sc))
                                            font.weight: Font.Bold
                                            elide: Text.ElideRight
                                        }
                                        Rectangle {
                                            height: Math.round(17 * root.sc)
                                            radius: root.themeLang === "swiss" ? 0 : 4
                                            implicitWidth: pillRow.implicitWidth + 10
                                            color: root.ragTint(modelData.rag, root.themeIsLight)
                                            Row {
                                                id: pillRow; anchors.centerIn: parent; spacing: 4
                                                Rectangle { width: 5; height: 5; radius: root.themeLang === "swiss" ? 0 : 2.5; anchors.verticalCenter: parent.verticalCenter; color: root.ragColor(modelData.rag) }
                                                Text {
                                                    text: root.ragLabel(modelData.rag)
                                                    color: root.ragColor(modelData.rag)
                                                    font.family: root.themeMonoFont
                                                    font.pixelSize: Math.max(7.2, Math.round(8.2 * root.sc))
                                                    font.weight: Font.Bold
                                                }
                                            }
                                        }
                                    }

                                    // Hero KPI number (lớn, phân cấp chữ cực mạnh)
                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 5
                                        Text {
                                            text: String(modelData.value || "—")
                                            color: root.themeText
                                            font.family: root.themeLang === "editorial" ? root.themeTitleFont : root.themeFont
                                            font.pixelSize: Math.round(Math.max(19, Math.min(34, (root.themeLang === "swiss" || root.themeLang === "editorial" ? 31 : 28) * root.sc)))
                                            font.weight: Font.Bold
                                            font.letterSpacing: -0.8
                                        }
                                        Text {
                                            Layout.alignment: Qt.AlignBottom; Layout.bottomMargin: 4
                                            text: String(modelData.unit || "")
                                            color: root.themeMuted
                                            font.family: root.themeMonoFont
                                            font.pixelSize: Math.max(9.5, Math.round(11.5 * root.sc))
                                            font.weight: Font.DemiBold
                                        }
                                        Item { Layout.fillWidth: true }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true; spacing: 2
                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData.delta || ""
                                            color: root.ragColor(modelData.rag)
                                            font.family: root.themeMonoFont
                                            font.pixelSize: Math.max(8.5, Math.round(9.5 * root.sc))
                                            font.weight: Font.Bold; elide: Text.ElideRight
                                        }
                                        Text {
                                            visible: text.length > 0; Layout.fillWidth: true
                                            text: modelData.target || ""
                                            color: root.themeMuted; font.family: root.themeFont
                                            font.pixelSize: Math.max(8, Math.round(9.2 * root.sc)); elide: Text.ElideRight
                                        }
                                    }

                                    // Sparkline Trend Canvas
                                    Rectangle {
                                        Layout.fillWidth: true; Layout.fillHeight: true
                                        Layout.minimumHeight: Math.round(42 * root.sc); Layout.maximumHeight: Math.round(110 * root.sc)
                                        radius: root.themeLang === "swiss" ? 0 : Math.min(8, root.effRadius)
                                        color: root.themeLang === "editorial" ? DesignTokens.withAlpha(root.themeSurfaceAlt, 0.55) : root.cardFill(true)
                                        border.width: root.themeLang === "editorial" ? 0 : 1
                                        border.color: root.cardBorder()

                                        Canvas {
                                            anchors.fill: parent; anchors.margins: 6
                                            property var pts: modelData.sparkline || []
                                            property string lineCol: root.ragColor(modelData.rag)
                                            onPtsChanged: requestPaint()
                                            onLineColChanged: requestPaint()
                                            onWidthChanged: requestPaint()
                                            onHeightChanged: requestPaint()
                                            onPaint: {
                                                var ctx = getContext("2d")
                                                ctx.reset()
                                                var arr = (pts && pts.length >= 2) ? pts : [72, 76, 75, 78, 80]
                                                var minV = Number(arr[0]), maxV = Number(arr[0])
                                                for (var i = 1; i < arr.length; i++) {
                                                    var v = Number(arr[i])
                                                    if (v < minV) minV = v
                                                    if (v > maxV) maxV = v
                                                }
                                                var span = Math.max(0.001, maxV - minV)
                                                var padY = 4, plotH = Math.max(8, height - padY * 2)
                                                var stepX = width / Math.max(1, arr.length - 1)

                                                ctx.beginPath()
                                                for (var j = 0; j < arr.length; j++) {
                                                    var x = j * stepX
                                                    var y = padY + plotH - ((Number(arr[j]) - minV) / span) * plotH
                                                    if (j === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
                                                }
                                                ctx.lineTo(width, height); ctx.lineTo(0, height); ctx.closePath()
                                                var c = Qt.color(lineCol)
                                                ctx.fillStyle = Qt.rgba(c.r, c.g, c.b, 0.16)
                                                ctx.fill()

                                                ctx.beginPath()
                                                for (var k = 0; k < arr.length; k++) {
                                                    var px = k * stepX
                                                    var py = padY + plotH - ((Number(arr[k]) - minV) / span) * plotH
                                                    if (k === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py)
                                                }
                                                ctx.strokeStyle = lineCol; ctx.lineWidth = 2.0; ctx.stroke()

                                                var lx = (arr.length - 1) * stepX
                                                var ly = padY + plotH - ((Number(arr[arr.length - 1]) - minV) / span) * plotH
                                                ctx.beginPath(); ctx.arc(lx, ly, 3.2, 0, Math.PI * 2); ctx.fillStyle = lineCol; ctx.fill()
                                            }
                                        }
                                    }

                                    // Progress Bar
                                    ColumnLayout {
                                        Layout.fillWidth: true; spacing: 3
                                        RowLayout {
                                            Layout.fillWidth: true
                                            Text { text: "Bám ngưỡng"; color: root.themeMuted; font.family: root.themeFont; font.pixelSize: Math.max(7.5, Math.round(8.4 * root.sc)) }
                                            Item { Layout.fillWidth: true }
                                            Text { text: Math.round(parent.parent.parent.parent.progVal) + "%"; color: root.ragColor(modelData.rag); font.family: root.themeMonoFont; font.pixelSize: Math.max(7.5, Math.round(8.6 * root.sc)); font.weight: Font.Bold }
                                        }
                                        Rectangle {
                                            Layout.fillWidth: true; height: 5; radius: root.themeLang === "swiss" ? 0 : 2.5
                                            color: root.cardFill(true)
                                            Rectangle { width: parent.width * (parent.parent.parent.parent.progVal / 100.0); height: parent.height; radius: parent.radius; color: root.ragColor(modelData.rag) }
                                        }
                                    }

                                    Rectangle { Layout.fillWidth: true; height: 1; color: root.themeBorder; opacity: 0.65 }

                                    Text {
                                        Layout.fillWidth: true; Layout.minimumHeight: Math.round(32 * root.sc)
                                        text: modelData.reason || "Theo dõi sát độ lệch so với ngưỡng mục tiêu kỳ này."
                                        color: root.themeText; opacity: 0.88
                                        font.family: root.themeFont; font.pixelSize: Math.max(8.5, Math.round(9.8 * root.sc))
                                        wrapMode: Text.WordWrap; elide: Text.ElideRight; maximumLineCount: 3; lineHeight: 1.28
                                    }
                                }
                            }
                        }
                    }

                    // Bottom Action Strip (unboxed hairline for Editorial!)
                    Rectangle {
                        visible: (slideData.bullets || []).length > 0
                        Layout.fillWidth: true
                        implicitHeight: Math.round(32 * root.sc)
                        radius: root.themeLang === "editorial" ? 0 : root.effRadius
                        color: root.themeLang === "editorial" ? "transparent" : root.cardFill(true)
                        border.width: root.themeLang === "editorial" ? 0 : 1
                        border.color: root.cardBorder()

                        Rectangle { visible: root.themeLang === "editorial"; anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: root.themeBorder }
                        Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 4; color: root.themeAccent }
                        Text {
                            anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 10
                            verticalAlignment: Text.AlignVCenter
                            text: (slideData.bullets || [])[0] || ""
                            color: root.themeText; font.family: root.themeFont
                            font.pixelSize: Math.max(9, Math.round(10.2 * root.sc)); font.weight: Font.Medium; elide: Text.ElideRight
                        }
                    }
                }

                // ---------- B. CHART LAYOUT (BIỂU ĐỒ + NHÃN TRỰC TIẾP + ĐƯỜNG MỤC TIÊU + ANNOTATION + INSIGHT RAIL ÍT KHUNG) ----------
                RowLayout {
                    visible: root.currentLayout === "chart"
                    anchors.fill: parent
                    spacing: Math.round(14 * root.sc)

                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 66
                        radius: root.themeLang === "editorial" ? 0 : root.effRadius
                        color: root.themeLang === "editorial" ? "transparent" : root.cardFill(false)
                        border.width: root.themeLang === "editorial" ? 0 : 1
                        border.color: root.cardBorder()

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: Math.round((root.themeLang === "editorial" ? 4 : 11) * root.sc)
                            spacing: Math.round(7 * root.sc)

                            Rectangle {
                                visible: Boolean(slideData.chart && slideData.chart.annotation)
                                Layout.fillWidth: true
                                implicitHeight: annTxt.implicitHeight + 10
                                radius: root.themeLang === "swiss" ? 0 : Math.min(6, root.effRadius)
                                color: root.themeLang === "editorial" ? "transparent" : DesignTokens.withAlpha(root.themeAccent, root.themeIsLight ? 0.10 : 0.16)
                                Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 3.5; color: root.themeAccent }
                                Text {
                                    id: annTxt; anchors.fill: parent; anchors.leftMargin: 11; anchors.rightMargin: 8; anchors.topMargin: 5; anchors.bottomMargin: 5
                                    text: (slideData.chart && slideData.chart.annotation) || ""
                                    color: root.themeText; font.family: root.themeFont
                                    font.pixelSize: Math.max(8.5, Math.round(9.8 * root.sc)); font.weight: Font.DemiBold; elide: Text.ElideRight
                                }
                            }

                            Canvas {
                                id: chartCanvas
                                Layout.fillWidth: true; Layout.fillHeight: true
                                property var chartObj: slideData.chart || null
                                property var pal: root.themeChartPalette
                                property string lang: root.themeLang
                                property string accentHex: root.themeAccent
                                property string textHex: root.themeText
                                property string mutedHex: root.themeMuted
                                property string gridHex: root.themeBorder
                                property string surfHex: root.themeLang === "editorial" ? root.themeBg : root.themeSurface
                                property string sansF: root.themeFont
                                property string monoF: root.themeMonoFont

                                onChartObjChanged: requestPaint()
                                onPalChanged: requestPaint()
                                onLangChanged: requestPaint()
                                onAccentHexChanged: requestPaint()
                                onTextHexChanged: requestPaint()
                                onWidthChanged: requestPaint()
                                onHeightChanged: requestPaint()

                                onPaint: {
                                    var ctx = getContext("2d")
                                    ctx.reset()
                                    var ch = chartObj
                                    if (!ch || !ch.categories || !ch.series || ch.series.length === 0) {
                                        ctx.fillStyle = mutedHex; ctx.font = '11px "' + sansF + '"'; ctx.fillText("Chưa có dữ liệu biểu đồ", 12, 24); return
                                    }
                                    var w = width, h = height
                                    var ctype = String(ch.type || "column").toLowerCase()
                                    var cats = ch.categories, series = ch.series
                                    var palette = (pal && pal.length >= 3) ? pal : [accentHex, "#5B8DEF", "#2EB872", "#E5B43B", "#8B9CB3"]
                                    var unit = String(ch.unit || "")
                                    var qSans = '"' + sansF + '"', qMono = '"' + monoF + '"'
                                    var topPad = 30, legendLeft = w - 4

                                    if (ctype !== "pie") {
                                        var lxPos = w - 4
                                        ctx.font = "600 9.5px " + qSans
                                        for (var lg = series.length - 1; lg >= 0; lg--) {
                                            var sName = String(series[lg].name || ("S" + (lg + 1))).slice(0, 16)
                                            var tw = ctx.measureText(sName).width
                                            lxPos -= tw; ctx.fillStyle = mutedHex; ctx.fillText(sName, lxPos, 12)
                                            lxPos -= 13; ctx.fillStyle = palette[lg % palette.length]; ctx.fillRect(lxPos, 4, 8, 8)
                                            lxPos -= 12
                                        }
                                        legendLeft = lxPos
                                    }
                                    if (ch.title) {
                                        ctx.fillStyle = textHex; ctx.font = "700 11px " + qSans
                                        var rawTitle = String(ch.title)
                                        var maxTitleW = Math.max(120, legendLeft - 10)
                                        while (rawTitle.length > 12 && ctx.measureText(rawTitle).width > maxTitleW) rawTitle = rawTitle.slice(0, -2) + "…"
                                        ctx.fillText(rawTitle, 2, 12)
                                    }

                                    if (ctype === "pie") {
                                        var vals = series[0].values || [], sum = 0
                                        for (var i = 0; i < vals.length; i++) sum += Math.max(0, Number(vals[i]) || 0)
                                        if (sum <= 0) sum = 1
                                        var cx = w * 0.34, cy = topPad + (h - topPad) * 0.50
                                        var rad = Math.max(24, Math.min(w * 0.27, (h - topPad) * 0.42))
                                        var angle = -Math.PI / 2
                                        for (var p = 0; p < cats.length; p++) {
                                            var v = Math.max(0, Number(vals[p]) || 0)
                                            var sweep = (v / sum) * Math.PI * 2
                                            ctx.beginPath(); ctx.moveTo(cx, cy); ctx.arc(cx, cy, rad, angle, angle + sweep); ctx.closePath()
                                            ctx.fillStyle = palette[p % palette.length]; ctx.fill()
                                            angle += sweep
                                            var pct = Math.round((v / sum) * 100), ly = topPad + 20 + p * 22
                                            ctx.fillStyle = palette[p % palette.length]; ctx.fillRect(w * 0.64, ly - 8, 10, 10)
                                            ctx.fillStyle = textHex; ctx.font = "600 10px " + qSans; ctx.fillText(String(cats[p]).slice(0, 18), w * 0.64 + 16, ly)
                                            ctx.fillStyle = mutedHex; ctx.font = "600 10px " + qMono; ctx.fillText(v + unit + " (" + pct + "%)", w * 0.64 + 16, ly + 11)
                                        }
                                        ctx.beginPath(); ctx.arc(cx, cy, rad * 0.48, 0, Math.PI * 2); ctx.fillStyle = surfHex; ctx.fill()
                                        return
                                    }

                                    var hasTarget = ch.target_value !== undefined && Number(ch.target_value) > 0
                                    var padL = 34, padR = hasTarget ? 80 : 14, padB = 24
                                    var plotW = Math.max(40, w - padL - padR), plotH = Math.max(40, h - topPad - padB)
                                    var maxV = 1
                                    for (var s = 0; s < series.length; s++) {
                                        var sv = series[s].values || []
                                        for (var k = 0; k < sv.length; k++) if (Number(sv[k]) > maxV) maxV = Number(sv[k])
                                    }
                                    if (hasTarget && Number(ch.target_value) > maxV) maxV = Number(ch.target_value)
                                    maxV = maxV * 1.18

                                    ctx.strokeStyle = gridHex; ctx.globalAlpha = lang === "swiss" ? 0.35 : 0.55; ctx.lineWidth = 1
                                    ctx.fillStyle = mutedHex; ctx.font = "9px " + qMono
                                    for (var g = 0; g <= 4; g++) {
                                        var gy = topPad + plotH - (plotH * g / 4)
                                        ctx.beginPath(); ctx.moveTo(padL, gy); ctx.lineTo(padL + plotW, gy); ctx.stroke()
                                        ctx.globalAlpha = 1.0
                                        ctx.fillText(Math.round(maxV * g / 4).toString() + (g === 4 && unit ? unit : ""), 2, gy + 3)
                                        ctx.globalAlpha = lang === "swiss" ? 0.35 : 0.55
                                    }
                                    ctx.globalAlpha = 1.0

                                    var barLabels = [], stepW = plotW / Math.max(1, cats.length)
                                    if (ctype === "line") {
                                        for (var ls = 0; ls < series.length; ls++) {
                                            var lvals = series[ls].values || []
                                            ctx.strokeStyle = palette[ls % palette.length]; ctx.lineWidth = 2.6; ctx.beginPath()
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
                                                ctx.beginPath(); ctx.arc(dx, dy, 3.8, 0, Math.PI * 2); ctx.fillStyle = palette[ls % palette.length]; ctx.fill()
                                                if (ls === 0) barLabels.push({ x: dx, y: dy - 8, txt: parseFloat(dv.toFixed(4)) + unit, primary: true })
                                            }
                                        }
                                    } else {
                                        var groupW = stepW * 0.66, barGap = 4
                                        var barW = Math.max(10, (groupW - barGap * (series.length - 1)) / Math.max(1, series.length))
                                        for (var ci = 0; ci < cats.length; ci++) {
                                            var gx = padL + stepW * ci + (stepW - groupW) / 2
                                            for (var bs = 0; bs < series.length; bs++) {
                                                var bv = Number((series[bs].values || [])[ci]) || 0
                                                var bh = Math.max(2, (bv / maxV) * plotH)
                                                var bx = gx + bs * (barW + barGap), by = topPad + plotH - bh
                                                var barCol = palette[bs % palette.length]
                                                if (bs === 0 && hasTarget && bv < Number(ch.target_value) - 5) barCol = root.themeIsLight ? "#B91C1C" : "#F87171"
                                                ctx.fillStyle = barCol; ctx.fillRect(bx, by, barW, bh)
                                                var lbl = parseFloat(bv.toFixed(4)).toString() + unit
                                                barLabels.push({ x: bx + barW / 2, y: by - 5, txt: lbl, primary: bs === 0 })
                                            }
                                        }
                                    }

                                    if (hasTarget) {
                                        var ty = topPad + plotH - (Number(ch.target_value) / maxV) * plotH
                                        ctx.save(); ctx.setLineDash([5, 4])
                                        ctx.strokeStyle = root.themeIsLight ? "#147236" : "#34D399"; ctx.lineWidth = 1.6
                                        ctx.beginPath(); ctx.moveTo(padL, ty); ctx.lineTo(padL + plotW + 4, ty); ctx.stroke(); ctx.restore()
                                        var tLbl = String(ch.target_label || ("KH " + ch.target_value + unit)).replace("Mục tiêu ", "KH ")
                                        ctx.font = "700 8.5px " + qMono
                                        var pillW = Math.min(74, ctx.measureText(tLbl).width + 10)
                                        ctx.fillStyle = root.themeIsLight ? "rgba(20,114,54,0.14)" : "rgba(52,211,153,0.20)"
                                        ctx.fillRect(padL + plotW + 5, ty - 8, pillW, 16)
                                        ctx.fillStyle = root.themeIsLight ? "#147236" : "#34D399"
                                        ctx.fillText(tLbl, padL + plotW + 10, ty + 3)
                                    }

                                    for (var bl = 0; bl < barLabels.length; bl++) {
                                        var item = barLabels[bl]
                                        ctx.font = (item.primary ? "700 " : "500 ") + "9px " + qMono
                                        var lw = ctx.measureText(item.txt).width
                                        ctx.fillStyle = surfHex; ctx.fillRect(item.x - lw / 2 - 2, item.y - 9, lw + 4, 11)
                                        ctx.fillStyle = item.primary ? textHex : mutedHex
                                        ctx.fillText(item.txt, item.x - lw / 2, item.y)
                                    }

                                    ctx.fillStyle = textHex; ctx.font = "600 10px " + qSans
                                    for (var xi = 0; xi < cats.length; xi++) {
                                        var cText = String(cats[xi]).slice(0, 14)
                                        var cw2 = ctx.measureText(cText).width
                                        ctx.fillText(cText, padL + stepW * xi + (stepW - cw2) / 2, h - 6)
                                    }
                                }
                            }
                        }
                    }

                    // Insight Rail ít đóng khung (đường kẻ mảnh Editorial/Swiss, header xanh dầu Duotone, kính mờ Glass)
                    Rectangle {
                        visible: (slideData.bullets || []).length > 0
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 34
                        radius: root.themeLang === "glass" ? root.effRadius : 0
                        color: (root.themeLang === "editorial" || root.themeLang === "swiss") ? "transparent" : root.cardFill(false)
                        border.width: (root.themeLang === "editorial" || root.themeLang === "swiss" || root.themeLang === "duotone") ? 0 : 1
                        border.color: root.cardBorder()

                        Rectangle {
                            visible: root.themeLang === "editorial" || root.themeLang === "swiss"
                            anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
                            width: root.themeLang === "swiss" ? 3 : 1
                            color: root.themeLang === "swiss" ? root.themeAccent2 : root.themeBorder
                        }

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: Math.round((root.themeLang === "editorial" ? 12 : 10) * root.sc)
                            anchors.topMargin: root.themeLang === "duotone" ? 0 : Math.round(10 * root.sc)
                            spacing: Math.round(6 * root.sc)

                            Rectangle {
                                Layout.fillWidth: true; height: Math.round(26 * root.sc)
                                color: root.themeLang === "duotone" ? root.themeAccent2 : "transparent"
                                Text {
                                    anchors.fill: parent; anchors.leftMargin: root.themeLang === "duotone" ? 8 : 0
                                    verticalAlignment: Text.AlignVCenter
                                    text: "NHẬN ĐỊNH & HÀNH ĐỘNG"
                                    color: root.themeLang === "duotone" ? "#FFFFFF" : root.themeAccent
                                    font.family: root.themeMonoFont
                                    font.pixelSize: Math.max(8, Math.round(9 * root.sc)); font.weight: Font.Bold; font.letterSpacing: 0.7
                                }
                                Rectangle { visible: root.themeLang !== "duotone"; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: root.themeLang === "swiss" ? root.themeAccent : root.themeBorder }
                            }

                            Repeater {
                                model: (slideData.bullets || []).slice(0, 4)
                                Item {
                                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.maximumHeight: Math.round(78 * root.sc)
                                    RowLayout {
                                        anchors.fill: parent; anchors.topMargin: 4; anchors.bottomMargin: 4; spacing: 8
                                        Text {
                                            Layout.alignment: Qt.AlignTop
                                            text: "0" + (index + 1)
                                            color: root.themeAccent; font.family: root.themeMonoFont
                                            font.pixelSize: Math.max(9, Math.round(10.5 * root.sc)); font.weight: Font.Bold
                                        }
                                        Text {
                                            Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
                                            text: String(modelData)
                                            color: root.themeText; font.family: root.themeFont
                                            font.pixelSize: Math.max(8.5, Math.round(9.8 * root.sc))
                                            wrapMode: Text.WordWrap; elide: Text.ElideRight; maximumLineCount: 4; lineHeight: 1.28
                                        }
                                    }
                                    Rectangle { visible: index < 3; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: root.themeBorder; opacity: 0.5 }
                                }
                            }
                            Item { Layout.fillHeight: true }
                        }
                    }
                }

                // ---------- C. TABLE & RISK-ACTION LAYOUT (HEADER ĐẬM THEO THEME + ZEBRA + NHẤN HÀNG NGUY CƠ) ----------
                ColumnLayout {
                    id: tableLayoutRoot
                    visible: root.currentLayout === "table" || root.currentLayout === "risk-action"
                    anchors.fill: parent
                    spacing: Math.round(8 * root.sc)

                    property bool isRiskMode: root.currentLayout === "risk-action" && (slideData.risks || []).length > 0
                    property var tblHeaders: isRiskMode ? ["Rủi ro / Vấn đề", "Tác động", "Mức", "Hành động khắc phục", "Owner", "Hạn"] : ((slideData.table && slideData.table.headers) ? slideData.table.headers.slice(0, 8) : [])
                    property var tblRows: {
                        if (isRiskMode) return slideData.risks.slice(0, 7).map(function(r) { return [r.risk || "", r.impact || "", root.ragLabel(r.rag), r.action || "", r.owner || "", r.deadline || ""] })
                        return (slideData.table && slideData.table.rows) ? slideData.table.rows.slice(0, 8).map(function(r) { return r.slice(0, 8) }) : []
                    }
                    property var hlRows: (slideData.table && slideData.table.highlight_rows) ? slideData.table.highlight_rows : []
                    property int riskRedCount: { var c = 0, a = slideData.risks || []; for (var i = 0; i < a.length; i++) if (String(a[i].rag || "").toLowerCase() === "red") c++; return c }
                    property int riskAmberCount: { var c = 0, a = slideData.risks || []; for (var i = 0; i < a.length; i++) if (String(a[i].rag || "").toLowerCase() === "amber") c++; return c }
                    property int riskOwnerCount: { var c = 0, a = slideData.risks || []; for (var i = 0; i < a.length; i++) if (String(a[i].owner || "").trim().length > 0) c++; return c }
                    property var takeawayCards: {
                        var b = slideData.bullets || []
                        if (b.length > 0) return b.slice(0, 2)
                        if (isRiskMode) return [
                            "Cơ chế kiểm soát CAPA: Rà soát tiến độ sáng thứ Tư hằng tuần; hạng mục ĐỎ quá hạn >48h tự động leo thang.",
                            "Tiêu chí đóng rủi ro: Xác nhận chạy ổn định 72h liên tục sau khắc phục đạt ngưỡng OEE & PPM mục tiêu."
                        ]
                        return []
                    }
                    property int tblHeaderH: Math.round(30 * root.sc)
                    property int tblRowH: {
                        var cnt = Math.max(1, tblRows.length)
                        var maxRowH = Math.round(46 * root.sc), minRowH = Math.round(22 * root.sc)
                        var reserve = (isRiskMode ? Math.round(52 * root.sc) : 0) + (takeawayCards.length > 0 ? Math.round(62 * root.sc) : 0) + Math.round(20 * root.sc)
                        var avail = Math.max(minRowH * cnt, tableLayoutRoot.height - tblHeaderH - reserve)
                        return Math.max(minRowH, Math.min(maxRowH, Math.floor(avail / cnt)))
                    }

                    function colWeight(colIdx, totalCols) {
                        if (isRiskMode) { var w = [23, 21, 9, 25, 13, 9]; return colIdx < w.length ? w[colIdx] : 15 }
                        if (totalCols === 6) { var wt = [18, 16, 15, 17, 16, 18]; return colIdx < wt.length ? wt[colIdx] : 16 }
                        return 100
                    }

                    RowLayout {
                        visible: tableLayoutRoot.isRiskMode
                        Layout.fillWidth: true; Layout.preferredHeight: Math.round(46 * root.sc); Layout.maximumHeight: Math.round(50 * root.sc)
                        spacing: Math.round(8 * root.sc)
                        Repeater {
                            model: [
                                { k: "TỔNG RỦI RO", v: String((slideData.risks || []).length) + " hạng mục", c: root.themeAccent, bg: root.cardFill(false) },
                                { k: "MỨC ĐỎ (NGUY CƠ)", v: String(tableLayoutRoot.riskRedCount) + " ưu tiên nóng", c: root.ragColor("red"), bg: root.ragTint("red", root.themeIsLight) },
                                { k: "MỨC VÀNG (CẢNH BÁO)", v: String(tableLayoutRoot.riskAmberCount) + " cần theo dõi", c: root.ragColor("amber"), bg: root.ragTint("amber", root.themeIsLight) },
                                { k: "PHÂN CÔNG OWNER", v: tableLayoutRoot.riskOwnerCount + "/" + Math.max(1, (slideData.risks || []).length) + " đã giao chốt", c: root.ragColor("green"), bg: root.ragTint("green", root.themeIsLight) }
                            ]
                            Rectangle {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                radius: root.themeLang === "swiss" ? 0 : Math.min(8, root.effRadius)
                                color: modelData.bg; border.width: 1; border.color: root.cardBorder()
                                Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 3.5; color: modelData.c }
                                ColumnLayout {
                                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 8; spacing: 1
                                    Text { text: modelData.k; color: root.themeMuted; font.family: root.themeFont; font.pixelSize: Math.max(7.2, Math.round(8 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight }
                                    Text { text: modelData.v; color: root.themeText; font.family: root.themeMonoFont; font.pixelSize: Math.max(9.5, Math.round(11.2 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight }
                                }
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: tableLayoutRoot.tblHeaderH + tableLayoutRoot.tblRows.length * tableLayoutRoot.tblRowH + 2
                        radius: root.themeLang === "glass" ? Math.round(10 * root.sc) : (root.themeLang === "swiss" ? 0 : Math.min(4, root.effRadius))
                        color: root.cardFill(false)
                        border.width: root.themeLang === "editorial" ? 0 : 1
                        border.color: root.themeLang === "duotone" ? root.themeAccent2 : root.cardBorder()
                        clip: true

                        ColumnLayout {
                            anchors.fill: parent; spacing: 0

                            Rectangle {
                                Layout.fillWidth: true; Layout.preferredHeight: tableLayoutRoot.tblHeaderH
                                color: root.tableHeaderBg()
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12; spacing: 14
                                    Repeater {
                                        model: tableLayoutRoot.tblHeaders
                                        Item {
                                            Layout.fillWidth: true; Layout.fillHeight: true
                                            Layout.preferredWidth: tableLayoutRoot.colWeight(index, tableLayoutRoot.tblHeaders.length)
                                            Text {
                                                anchors.fill: parent; verticalAlignment: Text.AlignVCenter
                                                horizontalAlignment: {
                                                    var rows = tableLayoutRoot.tblRows
                                                    if (rows && rows.length > 0 && index < rows[0].length && root.isNumericCell(rows[0][index])) return Text.AlignRight
                                                    return Text.AlignLeft
                                                }
                                                text: (root.themeLang === "swiss" || root.themeLang === "duotone" || root.themeLang === "blueprint") ? String(modelData).toUpperCase() : String(modelData)
                                                color: root.tableHeaderFg(index)
                                                font.family: root.themeLang === "blueprint" ? root.themeMonoFont : root.themeFont
                                                font.pixelSize: Math.max(8.2, Math.round(9.8 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight
                                            }
                                        }
                                    }
                                }
                                Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; height: root.themeLang === "editorial" ? 2 : 1; color: root.themeLang === "editorial" ? root.themeText : root.themeBorder }
                            }

                            Repeater {
                                model: tableLayoutRoot.tblRows
                                Rectangle {
                                    Layout.fillWidth: true; Layout.preferredHeight: tableLayoutRoot.tblRowH
                                    property int rowIdx: index
                                    property bool isHl: {
                                        var hl = tableLayoutRoot.hlRows
                                        if (hl && hl.indexOf(rowIdx) >= 0) return true
                                        for (var k = 0; k < modelData.length; k++) if (String(modelData[k]).toUpperCase() === "NGUY CƠ" || String(modelData[k]).toUpperCase() === "RED") return true
                                        return false
                                    }
                                    color: isHl
                                           ? (root.themeLang === "duotone" ? "#FDE3D2" : Qt.rgba(0.94, 0.27, 0.27, root.themeIsLight ? 0.11 : 0.16))
                                           : (rowIdx % 2 === 0 ? root.cardFill(false) : root.cardFill(true))

                                    Rectangle { visible: parent.isHl; anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 4; color: root.ragColor("red") }

                                    RowLayout {
                                        anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12; spacing: 14
                                        Repeater {
                                            model: modelData
                                            Item {
                                                Layout.fillWidth: true; Layout.fillHeight: true
                                                Layout.preferredWidth: tableLayoutRoot.colWeight(index, tableLayoutRoot.tblHeaders.length)
                                                property string cellStr: String(modelData)
                                                property bool isSt: root.isStatusCell(cellStr)
                                                property bool isNum: root.isNumericCell(cellStr)

                                                Rectangle {
                                                    visible: parent.isSt; anchors.verticalCenter: parent.verticalCenter
                                                    height: Math.round(19 * root.sc); radius: root.themeLang === "swiss" ? 0 : 4
                                                    implicitWidth: stLbl.implicitWidth + 12
                                                    color: root.ragTint(root.statusRag(parent.cellStr), root.themeIsLight)
                                                    Text {
                                                        id: stLbl; anchors.centerIn: parent; text: parent.parent.cellStr
                                                        color: root.ragColor(root.statusRag(parent.parent.cellStr))
                                                        font.family: root.themeMonoFont; font.pixelSize: Math.max(7.4, Math.round(8.4 * root.sc)); font.weight: Font.Bold
                                                    }
                                                }
                                                Text {
                                                    visible: !parent.isSt; anchors.fill: parent; verticalAlignment: Text.AlignVCenter
                                                    horizontalAlignment: parent.isNum ? Text.AlignRight : Text.AlignLeft
                                                    text: parent.cellStr; color: root.themeText
                                                    font.family: (parent.isNum || root.themeLang === "blueprint") ? root.themeMonoFont : root.themeFont
                                                    font.pixelSize: Math.max(8.5, Math.round(10 * root.sc))
                                                    font.weight: index === 0 ? Font.Bold : Font.Normal
                                                    wrapMode: parent.isNum ? Text.NoWrap : Text.WordWrap; maximumLineCount: 2; lineHeight: 1.18; elide: Text.ElideRight
                                                }
                                            }
                                        }
                                    }
                                    Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; height: 1; color: root.themeBorder; opacity: 0.55 }
                                }
                            }
                        }
                    }

                    RowLayout {
                        visible: tableLayoutRoot.takeawayCards.length > 0
                        Layout.fillWidth: true; Layout.preferredHeight: Math.round(54 * root.sc); Layout.maximumHeight: Math.round(68 * root.sc)
                        spacing: Math.round(12 * root.sc)
                        Repeater {
                            model: tableLayoutRoot.takeawayCards
                            Rectangle {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                radius: root.themeLang === "editorial" ? 0 : root.effRadius
                                color: root.themeLang === "editorial" ? "transparent" : root.cardFill(true)
                                border.width: root.themeLang === "editorial" ? 0 : 1; border.color: root.cardBorder()
                                Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 3.5; color: root.themeAccent }
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 8; spacing: 8
                                    Text { text: "0" + (index + 1); color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: 10; font.weight: Font.Bold; Layout.alignment: Qt.AlignVCenter }
                                    Text { Layout.fillWidth: true; text: String(modelData); color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.4, Math.round(9.8 * root.sc)); font.weight: Font.Medium; wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight }
                                }
                            }
                        }
                    }
                    Item { Layout.fillHeight: true }
                }

                // ---------- D. PROCESS LAYOUT (MẬT ĐỘ CÂN ĐỐI: THẺ BƯỚC CẤU TRÚC VÀO/RA/THỜI GIAN/PHỤ TRÁCH + DẢI KIỂM SOÁT SLA DƯỚI) ----------
                ColumnLayout {
                    id: processLayoutRoot
                    visible: root.currentLayout === "process"
                    anchors.fill: parent
                    spacing: Math.round(12 * root.sc)

                    property bool useChevron: root.themeLang === "swiss" || root.themeLang === "duotone" || root.themeLang === "data_journalism" || root.themeLang === "glass"
                    property var stepItems: (slideData.steps || []).slice(0, 5)
                    property bool hasStepMeta: {
                        for (var i = 0; i < stepItems.length; i++) {
                            var st = stepItems[i]
                            if (st && (st.input || st.output || st.duration || st.owner)) return true
                        }
                        return false
                    }
                    property int greenSteps: { var c = 0; for (var i = 0; i < stepItems.length; i++) if (String(stepItems[i].rag || "").toLowerCase() === "green") c++; return c }
                    property int amberSteps: { var c = 0; for (var i = 0; i < stepItems.length; i++) if (String(stepItems[i].rag || "").toLowerCase() === "amber") c++; return c }
                    property int redSteps: { var c = 0; for (var i = 0; i < stepItems.length; i++) if (String(stepItems[i].rag || "").toLowerCase() === "red") c++; return c }
                    property string durationSummary: {
                        var parts = []
                        for (var i = 0; i < stepItems.length; i++) {
                            var d = String(stepItems[i].duration || "").trim()
                            if (d.length > 0) parts.push(d)
                        }
                        return parts.length > 0 ? ("Nhịp bước: " + parts.slice(0, 4).join(" + ")) : (stepItems.length + " Gate liên hoàn — chốt kiểm đầu ra")
                    }
                    property var controlBullets: {
                        var b = slideData.bullets || []
                        if (b.length > 0) return b.slice(0, 3)
                        return [
                            "Chuẩn hóa bàn giao đầu vào/đầu ra giữa các công đoạn giúp giảm thời gian chờ và loại bỏ sai sót chuyển ca.",
                            "Mọi công đoạn ở mức Cảnh báo/Nguy cơ phải chốt xác nhận Gate trước khi chuyển sang bước kế tiếp."
                        ]
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: Math.round((processLayoutRoot.hasStepMeta ? 230 : 185) * root.sc)
                        spacing: Math.round((processLayoutRoot.useChevron ? 6 : 14) * root.sc)

                        Repeater {
                            model: processLayoutRoot.stepItems
                            ColumnLayout {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                spacing: Math.round(7 * root.sc)

                                // Header bước: Chevron mũi tên có hệ HOẶC Số bước kỹ thuật + thời lượng
                                Item {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: Math.round(38 * root.sc)

                                    Canvas {
                                        visible: processLayoutRoot.useChevron
                                        anchors.fill: parent
                                        property int idx: index
                                        property string lang: root.themeLang
                                        property string fillHex: (lang === "duotone" && idx % 2 === 1) ? root.themeAccent : (lang === "duotone" || lang === "swiss" ? (lang === "swiss" && idx === 0 ? root.themeAccent : root.themeAccent2) : root.themeSurfaceAlt)
                                        property string accHex: root.themeAccent
                                        onLangChanged: requestPaint()
                                        onFillHexChanged: requestPaint()
                                        onWidthChanged: requestPaint()
                                        onPaint: {
                                            var ctx = getContext("2d"); ctx.reset()
                                            var w = width, h = height, tip = Math.min(16, w * 0.13)
                                            ctx.beginPath()
                                            ctx.moveTo(0, 0)
                                            ctx.lineTo(w - tip, 0)
                                            ctx.lineTo(w, h / 2)
                                            ctx.lineTo(w - tip, h)
                                            ctx.lineTo(0, h)
                                            if (idx > 0) ctx.lineTo(tip, h / 2)
                                            ctx.closePath()
                                            var c = Qt.color(fillHex)
                                            ctx.fillStyle = (lang === "glass") ? Qt.rgba(c.r, c.g, c.b, 0.85) : fillHex
                                            ctx.fill()
                                            if (lang === "glass") { ctx.strokeStyle = accHex; ctx.lineWidth = 1.2; ctx.stroke() }
                                        }
                                        Text {
                                            anchors.centerIn: parent
                                            anchors.horizontalCenterOffset: index > 0 ? 4 : -2
                                            text: (modelData.step || ("0" + (index + 1))) + (modelData.duration ? (" · " + modelData.duration) : (" · BƯỚC " + (index + 1)))
                                            color: (root.themeLang === "swiss" || root.themeLang === "duotone") ? "#FFFFFF" : root.themeAccent
                                            font.family: root.themeMonoFont
                                            font.pixelSize: Math.max(8, Math.round(9.2 * root.sc)); font.weight: Font.Bold
                                        }
                                    }

                                    RowLayout {
                                        visible: !processLayoutRoot.useChevron
                                        anchors.fill: parent; spacing: 7
                                        Rectangle {
                                            visible: root.themeLang === "blueprint"
                                            width: Math.round(34 * root.sc); height: Math.round(30 * root.sc)
                                            color: root.themeSurfaceAlt; border.width: 1.5; border.color: root.themeAccent
                                            Text { anchors.centerIn: parent; text: modelData.step || ("0" + (index + 1)); color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.round(12 * root.sc); font.weight: Font.Bold }
                                        }
                                        Text {
                                            visible: root.themeLang === "editorial"
                                            text: modelData.step || ("0" + (index + 1))
                                            color: root.themeAccent; font.family: root.themeTitleFont
                                            font.pixelSize: Math.round(26 * root.sc); font.weight: Font.Bold
                                        }
                                        Rectangle {
                                            visible: Boolean(modelData.duration)
                                            height: Math.round(18 * root.sc); radius: root.themeLang === "swiss" ? 0 : 3
                                            implicitWidth: durChipTxt.implicitWidth + 10
                                            color: root.cardFill(true); border.width: 1; border.color: root.cardBorder()
                                            Text { id: durChipTxt; anchors.centerIn: parent; text: modelData.duration || ""; color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(7.2, Math.round(8.2 * root.sc)); font.weight: Font.Bold }
                                        }
                                        Rectangle { Layout.fillWidth: true; height: root.themeLang === "blueprint" ? 2 : 1; color: root.themeLang === "blueprint" ? root.themeAccent : root.themeBorder }
                                        Text { visible: index < (processLayoutRoot.stepItems.length - 1); text: "→"; color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.round(13 * root.sc); font.weight: Font.Bold }
                                    }
                                }

                                // Thân thẻ bước gọn chặt (không khoảng rỗng chết)
                                Rectangle {
                                    Layout.fillWidth: true; Layout.fillHeight: true
                                    radius: root.themeLang === "editorial" ? 0 : root.effRadius
                                    color: root.themeLang === "editorial" ? "transparent" : root.cardFill(false)
                                    border.width: root.themeLang === "editorial" ? 0 : 1
                                    border.color: root.cardBorder()
                                    clip: true

                                    Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 3; color: root.ragColor(modelData.rag) }

                                    ColumnLayout {
                                        anchors.fill: parent
                                        anchors.margins: Math.round((root.themeLang === "editorial" ? 4 : 10) * root.sc)
                                        anchors.topMargin: Math.round(10 * root.sc)
                                        spacing: Math.round(5 * root.sc)

                                        Text {
                                            Layout.fillWidth: true; text: modelData.title || ""
                                            color: root.themeText
                                            font.family: root.themeLang === "editorial" ? root.themeTitleFont : root.themeFont
                                            font.pixelSize: Math.max(9.5, Math.round(11.6 * root.sc)); font.weight: Font.Bold; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                                        }
                                        Text {
                                            Layout.fillWidth: true; text: modelData.detail || ""
                                            color: root.themeMuted; font.family: root.themeFont
                                            font.pixelSize: Math.max(8.5, Math.round(9.8 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.3; maximumLineCount: 3; elide: Text.ElideRight
                                        }

                                        // Bảng thông số cấu trúc bước (Đầu vào / Đầu ra / Chủ trì)
                                        Rectangle {
                                            visible: Boolean(modelData.input || modelData.output || modelData.owner)
                                            Layout.fillWidth: true
                                            Layout.topMargin: 2
                                            implicitHeight: metaCol.implicitHeight + 10
                                            radius: root.themeLang === "swiss" ? 0 : Math.min(4, root.effRadius)
                                            color: root.themeLang === "editorial" ? DesignTokens.withAlpha(root.themeSurfaceAlt, 0.55) : root.cardFill(true)
                                            border.width: root.themeLang === "editorial" ? 0 : 1
                                            border.color: root.cardBorder()

                                            ColumnLayout {
                                                id: metaCol
                                                anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                                anchors.margins: Math.round(6 * root.sc)
                                                spacing: 3
                                                RowLayout {
                                                    visible: Boolean(modelData.input)
                                                    Layout.fillWidth: true; spacing: 5
                                                    Text { Layout.preferredWidth: Math.round(44 * root.sc); text: "VÀO"; color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(7, Math.round(7.8 * root.sc)); font.weight: Font.Bold }
                                                    Text { Layout.fillWidth: true; text: modelData.input || ""; color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(7.6, Math.round(8.6 * root.sc)); elide: Text.ElideRight }
                                                }
                                                RowLayout {
                                                    visible: Boolean(modelData.output)
                                                    Layout.fillWidth: true; spacing: 5
                                                    Text { Layout.preferredWidth: Math.round(44 * root.sc); text: "RA"; color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(7, Math.round(7.8 * root.sc)); font.weight: Font.Bold }
                                                    Text { Layout.fillWidth: true; text: modelData.output || ""; color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(7.6, Math.round(8.6 * root.sc)); elide: Text.ElideRight }
                                                }
                                                RowLayout {
                                                    visible: Boolean(modelData.owner)
                                                    Layout.fillWidth: true; spacing: 5
                                                    Text { Layout.preferredWidth: Math.round(44 * root.sc); text: "CHỦ TRÌ"; color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(7, Math.round(7.8 * root.sc)); font.weight: Font.Bold }
                                                    Text { Layout.fillWidth: true; text: modelData.owner || ""; color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(7.6, Math.round(8.6 * root.sc)); font.weight: Font.Medium; elide: Text.ElideRight }
                                                }
                                            }
                                        }

                                        Item { Layout.fillHeight: true }
                                        Rectangle { Layout.fillWidth: true; height: 1; color: root.themeBorder; opacity: 0.55 }
                                        RowLayout {
                                            Layout.fillWidth: true
                                            Text {
                                                text: "GATE 0" + (index + 1)
                                                color: root.themeMuted; font.family: root.themeMonoFont
                                                font.pixelSize: Math.max(7.5, Math.round(8.4 * root.sc)); font.weight: Font.Bold
                                            }
                                            Item { Layout.fillWidth: true }
                                            Rectangle {
                                                height: Math.round(18 * root.sc); radius: root.themeLang === "swiss" ? 0 : 4
                                                implicitWidth: prRagTxt.implicitWidth + 10
                                                color: root.ragTint(modelData.rag, root.themeIsLight)
                                                Text {
                                                    id: prRagTxt; anchors.centerIn: parent
                                                    text: root.ragLabel(modelData.rag); color: root.ragColor(modelData.rag)
                                                    font.family: root.themeMonoFont; font.pixelSize: Math.max(7, Math.round(8.0 * root.sc)); font.weight: Font.Bold
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Dải kiểm soát quy trình & SLA gọn chặt (co chiều cao hợp lý, cấu trúc 3 tầng không rỗng đáy)
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: false
                        Layout.preferredHeight: Math.round(92 * root.sc)
                        Layout.maximumHeight: Math.round(104 * root.sc)
                        spacing: Math.round(12 * root.sc)

                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 34
                            radius: root.themeLang === "editorial" ? 0 : root.effRadius
                            color: root.themeLang === "editorial" ? "transparent" : root.cardFill(true)
                            border.width: root.themeLang === "editorial" ? 0 : 1; border.color: root.cardBorder()
                            Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 4; color: root.themeAccent }
                            ColumnLayout {
                                anchors.fill: parent; anchors.leftMargin: 13; anchors.rightMargin: 10; anchors.topMargin: 7; anchors.bottomMargin: 7; spacing: 4
                                RowLayout {
                                    Layout.fillWidth: true; spacing: 6
                                    Text { text: "KIỂM SOÁT QUY TRÌNH"; color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(7.4, Math.round(8.2 * root.sc)); font.weight: Font.Bold; Layout.fillWidth: true }
                                    Text { text: processLayoutRoot.stepItems.length + " GATE"; color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: Math.max(7.2, Math.round(8.0 * root.sc)); font.weight: Font.Bold }
                                }
                                // Thanh tỷ lệ trạng thái RAG các bước
                                Row {
                                    Layout.fillWidth: true; height: Math.max(4, Math.round(5 * root.sc)); spacing: 2
                                    property int tot: Math.max(1, processLayoutRoot.stepItems.length)
                                    Rectangle { visible: processLayoutRoot.greenSteps > 0; width: Math.max(8, (parent.width - 4) * (processLayoutRoot.greenSteps / parent.tot)); height: parent.height; radius: root.themeLang === "swiss" ? 0 : 2; color: root.ragColor("green") }
                                    Rectangle { visible: processLayoutRoot.amberSteps > 0; width: Math.max(8, (parent.width - 4) * (processLayoutRoot.amberSteps / parent.tot)); height: parent.height; radius: root.themeLang === "swiss" ? 0 : 2; color: root.ragColor("amber") }
                                    Rectangle { visible: processLayoutRoot.redSteps > 0; width: Math.max(8, (parent.width - 4) * (processLayoutRoot.redSteps / parent.tot)); height: parent.height; radius: root.themeLang === "swiss" ? 0 : 2; color: root.ragColor("red") }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: processLayoutRoot.greenSteps + " Đạt · " + processLayoutRoot.amberSteps + " Cảnh báo" + (processLayoutRoot.redSteps > 0 ? (" · " + processLayoutRoot.redSteps + " Nguy cơ") : "")
                                    color: root.themeText; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.5, Math.round(9.8 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: processLayoutRoot.durationSummary
                                    color: root.themeMuted; font.family: root.themeFont; font.pixelSize: Math.max(7.6, Math.round(8.6 * root.sc)); elide: Text.ElideRight
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 66
                            radius: root.themeLang === "editorial" ? 0 : root.effRadius
                            color: root.themeLang === "editorial" ? "transparent" : root.cardFill(false)
                            border.width: root.themeLang === "editorial" ? 0 : 1; border.color: root.cardBorder()
                            Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 2.5; color: root.themeAccent2 }
                            ColumnLayout {
                                anchors.fill: parent; anchors.leftMargin: Math.round(11 * root.sc); anchors.rightMargin: Math.round(10 * root.sc); anchors.topMargin: Math.round(7 * root.sc); anchors.bottomMargin: Math.round(7 * root.sc); spacing: Math.round(4 * root.sc)
                                Text {
                                    text: "QUY TẮC KIỂM SOÁT & SLA"
                                    color: root.themeMuted; font.family: root.themeMonoFont
                                    font.pixelSize: Math.max(7.2, Math.round(8.0 * root.sc)); font.weight: Font.Bold
                                }
                                Repeater {
                                    model: processLayoutRoot.controlBullets
                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 8
                                        Text { Layout.alignment: Qt.AlignTop; text: "0" + (index + 1); color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.0, Math.round(9.0 * root.sc)); font.weight: Font.Bold }
                                        Text { Layout.fillWidth: true; text: String(modelData); color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.4, Math.round(9.5 * root.sc)); wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                                    }
                                }
                                Item { Layout.fillHeight: true }
                            }
                        }
                    }
                }

                // ---------- E. TIMELINE LAYOUT ----------
                ColumnLayout {
                    visible: root.currentLayout === "timeline"
                    anchors.fill: parent
                    spacing: Math.round(12 * root.sc)

                    Item {
                        Layout.fillWidth: true; height: Math.round(52 * root.sc)
                        Rectangle {
                            anchors.bottom: parent.bottom; anchors.bottomMargin: 8
                            anchors.left: parent.left; anchors.right: parent.right
                            anchors.leftMargin: parent.width / Math.max(2, (slideData.milestones || slideData.steps || []).slice(0, 5).length * 2)
                            anchors.rightMargin: parent.width / Math.max(2, (slideData.milestones || slideData.steps || []).slice(0, 5).length * 2)
                            height: 3; color: root.themeLang === "blueprint" ? root.themeAccent : root.themeBorder
                        }
                        RowLayout {
                            anchors.fill: parent; spacing: Math.round(10 * root.sc)
                            Repeater {
                                model: (slideData.milestones || slideData.steps || []).slice(0, 5)
                                Item {
                                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 100
                                    Rectangle {
                                        anchors.top: parent.top; anchors.horizontalCenter: parent.horizontalCenter
                                        height: Math.round(23 * root.sc); radius: root.themeLang === "swiss" ? 0 : 4
                                        implicitWidth: msDate.implicitWidth + 16
                                        color: root.cardFill(true); border.width: 1; border.color: root.cardBorder()
                                        Text { id: msDate; anchors.centerIn: parent; text: modelData.date || modelData.step || ""; color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(9, Math.round(10.2 * root.sc)); font.weight: Font.Bold }
                                    }
                                    Rectangle {
                                        anchors.bottom: parent.bottom; anchors.bottomMargin: 2; anchors.horizontalCenter: parent.horizontalCenter
                                        width: 15; height: 15; radius: root.themeLang === "swiss" ? 0 : 7.5
                                        color: root.ragColor(modelData.rag); border.width: 2.5; border.color: root.themeBg
                                    }
                                }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true; Layout.fillHeight: true; spacing: Math.round(10 * root.sc)
                        Repeater {
                            model: (slideData.milestones || slideData.steps || []).slice(0, 5)
                            Rectangle {
                                Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 100
                                radius: root.themeLang === "editorial" ? 0 : root.effRadius
                                color: root.themeLang === "editorial" ? "transparent" : root.cardFill(false)
                                border.width: root.themeLang === "editorial" ? 0 : 1; border.color: root.cardBorder()
                                clip: true
                                Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 3.5; color: root.ragColor(modelData.rag) }
                                ColumnLayout {
                                    anchors.fill: parent; anchors.margins: Math.round(11 * root.sc); anchors.topMargin: Math.round(14 * root.sc); spacing: Math.round(8 * root.sc)
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Text { text: "GATE 0" + (index + 1); color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(9 * root.sc)); font.weight: Font.Bold }
                                        Item { Layout.fillWidth: true }
                                        Rectangle {
                                            height: Math.round(18 * root.sc); radius: root.themeLang === "swiss" ? 0 : 4; implicitWidth: msRagLbl.implicitWidth + 10
                                            color: root.ragTint(modelData.rag, root.themeIsLight)
                                            Text { id: msRagLbl; anchors.centerIn: parent; text: root.ragLabel(modelData.rag); color: root.ragColor(modelData.rag); font.family: root.themeMonoFont; font.pixelSize: Math.max(7, Math.round(8.2 * root.sc)); font.weight: Font.Bold }
                                        }
                                    }
                                    Text { Layout.fillWidth: true; text: modelData.title || ""; color: root.themeText; font.family: root.themeLang === "editorial" ? root.themeTitleFont : root.themeFont; font.pixelSize: Math.max(10, Math.round(12 * root.sc)); font.weight: Font.Bold; wrapMode: Text.WordWrap }
                                    Text { Layout.fillWidth: true; text: modelData.detail || ""; color: root.themeMuted; font.family: root.themeFont; font.pixelSize: Math.max(8.8, Math.round(10.2 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.32 }
                                    Item { Layout.fillHeight: true }
                                }
                            }
                        }
                    }
                }

                // ---------- F. TWO-COL & COMPARISON LAYOUT ----------
                RowLayout {
                    visible: root.currentLayout === "two-col" || root.currentLayout === "comparison"
                    anchors.fill: parent
                    spacing: Math.round((root.themeLang === "editorial" ? 20 : 12) * root.sc)

                    property var leftItems: {
                        var lb = slideData.left_bullets || []
                        if (lb.length > 0) return lb.slice(0, 6)
                        var b = slideData.bullets || []
                        return b.slice(0, Math.ceil(b.length / 2))
                    }
                    property var rightItems: {
                        var rb = slideData.right_bullets || []
                        if (rb.length > 0) return rb.slice(0, 6)
                        var b = slideData.bullets || []
                        return b.slice(Math.ceil(b.length / 2))
                    }
                    property real leftW: String(slideData.variant || "") === "asymmetric_60_40" ? 58 : (String(slideData.variant || "") === "asymmetric_40_60" ? 42 : 50)
                    property real rightW: 100 - leftW

                    Repeater {
                        model: [
                            { title: slideData.left_title || (root.currentLayout === "comparison" ? "Trước cải tiến" : "Phân tích hiện trạng"), items: parent.leftItems, weight: parent.leftW, accent: false },
                            { title: slideData.right_title || (root.currentLayout === "comparison" ? "Sau cải tiến" : "Giải pháp & Tín hiệu"), items: parent.rightItems, weight: parent.rightW, accent: true }
                        ]
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: modelData.weight
                            radius: root.themeLang === "editorial" ? 0 : root.effRadius
                            color: root.themeLang === "editorial" ? "transparent" : root.cardFill(false)
                            border.width: root.themeLang === "editorial" ? 0 : 1
                            border.color: modelData.accent ? DesignTokens.withAlpha(root.themeAccent, 0.55) : root.cardBorder()
                            clip: true

                            ColumnLayout {
                                anchors.fill: parent; spacing: 0
                                Rectangle {
                                    Layout.fillWidth: true; height: Math.round(34 * root.sc)
                                    color: root.themeLang === "editorial"
                                           ? "transparent"
                                           : ((root.themeLang === "duotone" || root.themeLang === "swiss")
                                              ? (modelData.accent ? root.themeAccent : root.themeAccent2)
                                              : root.cardFill(true))
                                    Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 3; color: modelData.accent ? root.themeAccent : root.themeAccent2 }
                                    Text {
                                        anchors.fill: parent; anchors.leftMargin: root.themeLang === "editorial" ? 0 : 12; anchors.rightMargin: 10
                                        verticalAlignment: Text.AlignVCenter
                                        text: modelData.title
                                        color: (root.themeLang === "duotone" || root.themeLang === "swiss") ? "#FFFFFF" : (modelData.accent ? root.themeAccent : root.themeText)
                                        font.family: root.themeLang === "editorial" ? root.themeTitleFont : root.themeFont
                                        font.pixelSize: Math.max(10.5, Math.round(12.2 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight
                                    }
                                    Rectangle { visible: root.themeLang === "editorial"; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: root.themeBorder }
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true; Layout.fillHeight: true
                                    Layout.margins: Math.round((root.themeLang === "editorial" ? 8 : 12) * root.sc)
                                    Layout.leftMargin: root.themeLang === "editorial" ? 0 : Math.round(12 * root.sc)
                                    spacing: Math.round(10 * root.sc)
                                    Repeater {
                                        model: modelData.items
                                        RowLayout {
                                            Layout.fillWidth: true; spacing: 9
                                            Text { Layout.alignment: Qt.AlignTop; text: "0" + (index + 1); color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(9, Math.round(10 * root.sc)); font.weight: Font.Bold }
                                            Text { Layout.fillWidth: true; text: String(modelData); color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(9.5, Math.round(11.2 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.32 }
                                        }
                                    }
                                    Item { Layout.fillHeight: true }
                                }
                            }
                        }
                    }
                }

                // ---------- G. IMAGE-CAPTION KỸ THUẬT (KHUNG ẢNH / SƠ ĐỒ THIẾT BỊ + CALLOUT ĐÁNH SỐ + BẢNG CHÚ THÍCH) ----------
                RowLayout {
                    id: imgCaptionRoot
                    visible: root.currentLayout === "image-caption"
                    anchors.fill: parent; spacing: Math.round(12 * root.sc)

                    property var calloutItems: (slideData.callouts || []).slice(0, 6)

                    Rectangle {
                        id: equipFrame
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 56
                        radius: root.effRadius; color: root.cardFill(true); border.width: 1
                        border.color: root.themeLang === "blueprint" ? root.themeAccent : root.cardBorder()
                        clip: true

                        Canvas {
                            anchors.fill: parent
                            anchors.margins: Math.round(10 * root.sc)
                            anchors.bottomMargin: Math.round(32 * root.sc)
                            property string acc: root.themeAccent
                            property string acc2: root.themeAccent2
                            property string bdr: root.themeBorder
                            property string surf: root.themeSurface
                            property string surfAlt: root.themeSurfaceAlt
                            property string muted: root.themeMuted
                            property string monoF: root.themeMonoFont
                            property var cos: imgCaptionRoot.calloutItems
                            onAccChanged: requestPaint()
                            onCosChanged: requestPaint()
                            onWidthChanged: requestPaint()
                            onHeightChanged: requestPaint()
                            onPaint: {
                                var ctx = getContext("2d"); ctx.reset()
                                var w = width, h = height
                                ctx.strokeStyle = bdr; ctx.globalAlpha = 0.25; ctx.lineWidth = 1
                                for (var gx = 28; gx < w; gx += 28) { ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, h); ctx.stroke() }
                                for (var gy = 28; gy < h; gy += 28) { ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(w, gy); ctx.stroke() }
                                ctx.globalAlpha = 1.0

                                var mx = w * 0.14, my = h * 0.12, mw = w * 0.72, mh = h * 0.76
                                ctx.fillStyle = surf; ctx.strokeStyle = acc; ctx.lineWidth = 1.8
                                ctx.fillRect(mx, my, mw, mh * 0.18); ctx.strokeRect(mx, my, mw, mh * 0.18)
                                ctx.strokeStyle = bdr; ctx.lineWidth = 1.4
                                ctx.fillRect(mx + mw * 0.08, my + mh * 0.18, mw * 0.10, mh * 0.56)
                                ctx.strokeRect(mx + mw * 0.08, my + mh * 0.18, mw * 0.10, mh * 0.56)
                                ctx.fillRect(mx + mw * 0.82, my + mh * 0.18, mw * 0.10, mh * 0.56)
                                ctx.strokeRect(mx + mw * 0.82, my + mh * 0.18, mw * 0.10, mh * 0.56)
                                ctx.fillStyle = surfAlt; ctx.strokeStyle = acc; ctx.lineWidth = 1.6
                                ctx.fillRect(mx + mw * 0.36, my + mh * 0.18, mw * 0.28, mh * 0.26)
                                ctx.strokeRect(mx + mw * 0.36, my + mh * 0.18, mw * 0.28, mh * 0.26)
                                ctx.fillStyle = surf; ctx.strokeStyle = acc2; ctx.lineWidth = 1.6
                                ctx.fillRect(mx + mw * 0.22, my + mh * 0.44, mw * 0.56, mh * 0.12)
                                ctx.strokeRect(mx + mw * 0.22, my + mh * 0.44, mw * 0.56, mh * 0.12)
                                ctx.fillStyle = surfAlt; ctx.strokeStyle = bdr; ctx.lineWidth = 1.2
                                ctx.fillRect(mx + mw * 0.66, my + mh * 0.20, mw * 0.14, mh * 0.20)
                                ctx.strokeRect(mx + mw * 0.66, my + mh * 0.20, mw * 0.14, mh * 0.20)
                                ctx.fillStyle = surf; ctx.strokeStyle = acc2; ctx.lineWidth = 1.8
                                ctx.fillRect(mx, my + mh * 0.74, mw, mh * 0.22); ctx.strokeRect(mx, my + mh * 0.74, mw, mh * 0.22)
                                ctx.strokeStyle = muted; ctx.lineWidth = 1
                                ctx.beginPath(); ctx.moveTo(mx, my - 8); ctx.lineTo(mx + mw, my - 8); ctx.stroke()
                                ctx.fillStyle = muted; ctx.font = '700 8.5px "' + monoF + '"'
                                ctx.fillText("FRONT ELEVATION  //  INSPECTION POINTS", mx + 6, my - 12)

                                var list = cos || []
                                for (var i = 0; i < list.length; i++) {
                                    var c = list[i]
                                    var px = Math.max(18, Math.min(w - 18, (Number(c.x || 50) / 100.0) * w))
                                    var py = Math.max(18, Math.min(h - 18, (Number(c.y || 50) / 100.0) * h))
                                    var col = root.ragColor(c.rag)
                                    ctx.beginPath(); ctx.arc(px, py, 12.5, 0, Math.PI * 2)
                                    ctx.fillStyle = col; ctx.fill()
                                    ctx.lineWidth = 2; ctx.strokeStyle = "#FFFFFF"; ctx.stroke()
                                    ctx.fillStyle = "#FFFFFF"; ctx.font = '700 10px "' + monoF + '"'
                                    ctx.textAlign = "center"; ctx.textBaseline = "middle"
                                    ctx.fillText(String(c.num || (i + 1)), px, py + 0.5)
                                }
                                ctx.textAlign = "left"; ctx.textBaseline = "alphabetic"
                            }
                        }

                        Rectangle {
                            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                            height: Math.round(28 * root.sc)
                            color: root.cardFill(false)
                            Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: root.themeBorder }
                            Text {
                                anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                                verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignHCenter
                                text: slideData.image_caption || "[KHUNG ẢNH / SƠ ĐỒ THIẾT BỊ HIỆN TRƯỜNG]"
                                color: root.themeMuted; font.family: root.themeMonoFont
                                font.pixelSize: Math.max(7.8, Math.round(8.8 * root.sc)); elide: Text.ElideRight
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 44
                        radius: root.themeLang === "editorial" ? 0 : root.effRadius
                        color: root.themeLang === "editorial" ? "transparent" : root.cardFill(false)
                        border.width: root.themeLang === "editorial" ? 0 : 1; border.color: root.cardBorder()
                        clip: true

                        ColumnLayout {
                            anchors.fill: parent; spacing: 0
                            Rectangle {
                                Layout.fillWidth: true; height: Math.round(30 * root.sc)
                                color: (root.themeLang === "swiss" || root.themeLang === "duotone") ? root.themeAccent2 : root.cardFill(true)
                                Text {
                                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; verticalAlignment: Text.AlignVCenter
                                    text: slideData.caption_title || (imgCaptionRoot.calloutItems.length > 0 ? "BẢNG CHÚ THÍCH CALLOUT KỸ THUẬT" : "Thông số & Chú thích kỹ thuật")
                                    color: (root.themeLang === "swiss" || root.themeLang === "duotone") ? "#FFFFFF" : root.themeAccent
                                    font.family: root.themeLang === "blueprint" ? root.themeMonoFont : root.themeFont
                                    font.pixelSize: Math.max(8.8, Math.round(10.2 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight
                                }
                                Rectangle { anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: root.themeBorder }
                            }

                            ColumnLayout {
                                visible: imgCaptionRoot.calloutItems.length > 0
                                Layout.fillWidth: true; Layout.fillHeight: true
                                Layout.margins: Math.round(9 * root.sc); spacing: Math.round(6 * root.sc)
                                Repeater {
                                    model: imgCaptionRoot.calloutItems
                                    Item {
                                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.maximumHeight: Math.round(56 * root.sc)
                                        RowLayout {
                                            anchors.fill: parent; spacing: 8
                                            Rectangle {
                                                width: Math.round(22 * root.sc); height: Math.round(22 * root.sc); radius: width / 2
                                                color: root.ragColor(modelData.rag); Layout.alignment: Qt.AlignVCenter
                                                Text { anchors.centerIn: parent; text: String(modelData.num || (index + 1)); color: "#FFFFFF"; font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(9 * root.sc)); font.weight: Font.Bold }
                                            }
                                            ColumnLayout {
                                                Layout.fillWidth: true; spacing: 1
                                                RowLayout {
                                                    Layout.fillWidth: true; spacing: 6
                                                    Text { Layout.fillWidth: true; text: modelData.part || ""; color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.6, Math.round(9.8 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight }
                                                    Rectangle {
                                                        visible: Boolean(modelData.status)
                                                        height: Math.round(16 * root.sc); radius: root.themeLang === "swiss" ? 0 : 3
                                                        implicitWidth: coStTxt.implicitWidth + 8
                                                        color: root.ragTint(modelData.rag, root.themeIsLight)
                                                        Text { id: coStTxt; anchors.centerIn: parent; text: modelData.status || ""; color: root.ragColor(modelData.rag); font.family: root.themeMonoFont; font.pixelSize: Math.max(6.8, Math.round(7.6 * root.sc)); font.weight: Font.Bold }
                                                    }
                                                }
                                                Text { Layout.fillWidth: true; text: modelData.spec || ""; color: root.themeMuted; font.family: root.themeLang === "blueprint" ? root.themeMonoFont : root.themeFont; font.pixelSize: Math.max(7.8, Math.round(8.8 * root.sc)); elide: Text.ElideRight }
                                            }
                                        }
                                        Rectangle { visible: index < imgCaptionRoot.calloutItems.length - 1; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: root.themeBorder; opacity: 0.45 }
                                    }
                                }
                                Rectangle {
                                    visible: (slideData.bullets || []).length > 0
                                    Layout.fillWidth: true; implicitHeight: Math.round(34 * root.sc)
                                    radius: root.themeLang === "swiss" ? 0 : 4; color: root.cardFill(true)
                                    Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 3; color: root.themeAccent }
                                    Text { anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 8; verticalAlignment: Text.AlignVCenter; text: (slideData.bullets || [])[0] || ""; color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(7.8, Math.round(8.8 * root.sc)); wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                                }
                                Item { Layout.fillHeight: true }
                            }

                            ColumnLayout {
                                visible: imgCaptionRoot.calloutItems.length === 0
                                Layout.fillWidth: true; Layout.fillHeight: true
                                Layout.margins: Math.round(10 * root.sc); spacing: 8
                                Repeater {
                                    model: (slideData.bullets || []).slice(0, 5)
                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 8
                                        Text { Layout.alignment: Qt.AlignTop; text: "0" + (index + 1); color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: 9; font.weight: Font.Bold }
                                        Text { Layout.fillWidth: true; text: String(modelData); color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.8, Math.round(10 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.28 }
                                    }
                                }
                                Item { Layout.fillHeight: true }
                            }
                        }
                    }
                }

                // ---------- H. CODE LAYOUT ----------
                RowLayout {
                    visible: root.currentLayout === "code"
                    anchors.fill: parent; spacing: Math.round(12 * root.sc)

                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 60
                        color: root.themeLang === "blueprint" ? "#081A33" : "#0C1016"
                        border.width: 1; border.color: root.cardBorder(); radius: root.effRadius; clip: true

                        ColumnLayout {
                            anchors.fill: parent; spacing: 0
                            Rectangle {
                                Layout.fillWidth: true; height: Math.round(28 * root.sc); color: "#151B24"
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; spacing: 8
                                    IconGlyph { name: "code"; width: 13; height: 13; strokeColor: root.themeAccent }
                                    Text { Layout.fillWidth: true; text: (slideData.code_block && slideData.code_block.filename) || "source_code"; color: "#E2E8F0"; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.5, Math.round(10 * root.sc)); font.weight: Font.DemiBold; elide: Text.ElideRight }
                                    Rectangle {
                                        height: 17; radius: 3; implicitWidth: langTag.implicitWidth + 10; color: DesignTokens.withAlpha(root.themeAccent, 0.22)
                                        Text { id: langTag; anchors.centerIn: parent; text: String((slideData.code_block && slideData.code_block.language) || "CODE").toUpperCase(); color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: 8; font.weight: Font.Bold }
                                    }
                                }
                                Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; height: 1; color: "#232C3A" }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true; Layout.fillHeight: true; Layout.margins: Math.round(10 * root.sc); spacing: 2
                                Repeater {
                                    model: String((slideData.code_block && slideData.code_block.code) || slideData.code || "# Chưa có mã nguồn").split("\n").slice(0, 16)
                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 10
                                        Text { Layout.preferredWidth: 18; horizontalAlignment: Text.AlignRight; text: String(index + 1); color: "#4B586E"; font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(9.5 * root.sc)) }
                                        Text {
                                            Layout.fillWidth: true; text: modelData
                                            color: { var t = String(modelData).trim(); if (t.startsWith("#") || t.startsWith("\"\"\"") || t.startsWith("//")) return "#7F91A8"; if (t.startsWith("def ") || t.startsWith("class ") || t.startsWith("return ") || t.startsWith("if ")) return "#93C5FD"; return "#E2E8F0" }
                                            font.family: root.themeMonoFont; font.pixelSize: Math.max(8.5, Math.round(9.8 * root.sc)); wrapMode: Text.NoWrap; elide: Text.ElideRight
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
                        color: root.themeLang === "editorial" ? "transparent" : root.cardFill(false)
                        border.width: root.themeLang === "editorial" ? 0 : 1; border.color: root.cardBorder(); radius: root.effRadius
                        ColumnLayout {
                            anchors.fill: parent; anchors.margins: Math.round(10 * root.sc); spacing: Math.round(8 * root.sc)
                            Text { text: slideData.right_title || "Tham số & Luồng xử lý"; color: root.themeAccent; font.family: root.themeFont; font.pixelSize: Math.max(9.5, Math.round(10.8 * root.sc)); font.weight: Font.Bold }
                            Rectangle { Layout.fillWidth: true; height: 1; color: root.themeBorder }
                            Repeater {
                                model: (slideData.bullets || []).slice(0, 5)
                                RowLayout {
                                    Layout.fillWidth: true; spacing: 8
                                    Text { Layout.alignment: Qt.AlignTop; text: "0" + (index + 1); color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: 10; font.weight: Font.Bold }
                                    Text { Layout.fillWidth: true; text: String(modelData); color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.5, Math.round(9.8 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.28 }
                                }
                            }
                            Item { Layout.fillHeight: true }
                        }
                    }
                }

                // ---------- I. AGENDA / SECTION TRANSITION (SỐ PHẦN KHỔNG LỒ THEO 6 NGÔN NGỮ THIẾT KẾ) ----------
                GridLayout {
                    visible: root.currentLayout === "agenda"
                    anchors.fill: parent
                    columns: 2
                    columnSpacing: Math.round((root.themeLang === "editorial" ? 24 : 14) * root.sc)
                    rowSpacing: Math.round(14 * root.sc)

                    Repeater {
                        model: (slideData.bullets || []).slice(0, 6)
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            radius: (root.themeLang === "editorial" || root.themeLang === "swiss") ? 0 : root.effRadius
                            color: (root.themeLang === "editorial" || root.themeLang === "swiss") ? "transparent" : root.cardFill(false)
                            border.width: (root.themeLang === "editorial" || root.themeLang === "swiss") ? 0 : 1
                            border.color: root.themeLang === "duotone" ? root.themeAccent2 : root.cardBorder()
                            clip: true

                            // Top accent rule for Editorial / Swiss / Data Journalism
                            Rectangle {
                                visible: root.themeLang === "editorial" || root.themeLang === "swiss" || root.themeLang === "data_journalism"
                                anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                                height: root.themeLang === "swiss" ? 3 : (root.themeLang === "data_journalism" ? 3 : 1)
                                color: root.themeLang === "swiss" ? "#111317" : (root.themeLang === "data_journalism" ? (index % 2 === 0 ? root.themeAccent : root.themeAccent2) : root.themeBorder)
                            }
                            Rectangle {
                                visible: root.themeLang === "editorial"
                                anchors.top: parent.top; anchors.left: parent.left; width: Math.round(48 * root.sc); height: 3; color: root.themeAccent
                            }
                            Rectangle {
                                visible: root.themeLang === "blueprint"
                                anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 4; color: root.themeAccent
                            }

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: root.themeLang === "duotone" ? 0 : Math.round(12 * root.sc)
                                anchors.rightMargin: Math.round(12 * root.sc)
                                spacing: Math.round(14 * root.sc)

                                // Duotone full-height solid numeral block
                                Rectangle {
                                    visible: root.themeLang === "duotone"
                                    Layout.fillHeight: true; Layout.preferredWidth: Math.round(64 * root.sc)
                                    color: index % 2 === 1 ? root.themeAccent : root.themeAccent2
                                    Text { anchors.centerIn: parent; text: "0" + (index + 1); color: "#FFFFFF"; font.family: root.themeTitleFont; font.pixelSize: Math.round(30 * root.sc); font.weight: Font.Bold }
                                }

                                // Swiss solid square numeral block
                                Rectangle {
                                    visible: root.themeLang === "swiss"
                                    Layout.preferredWidth: Math.round(58 * root.sc); Layout.preferredHeight: Math.round(58 * root.sc)
                                    color: index === 0 ? root.themeAccent : "#111317"
                                    Text { anchors.centerIn: parent; text: "0" + (index + 1); color: "#FFFFFF"; font.family: root.themeTitleFont; font.pixelSize: Math.round(28 * root.sc); font.weight: Font.Bold }
                                }

                                // Editorial / Blueprint / Glass / Data Journalism giant hero numeral
                                Column {
                                    visible: root.themeLang !== "duotone" && root.themeLang !== "swiss"
                                    spacing: 1
                                    Text { visible: root.themeLang === "blueprint"; text: "SEC // 0" + (index + 1); color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(7.5, Math.round(8.2 * root.sc)); font.weight: Font.Bold }
                                    Text {
                                        text: "0" + (index + 1)
                                        color: root.themeLang === "blueprint" ? root.themeText : (root.themeLang === "data_journalism" && index % 2 === 1 ? root.themeAccent2 : root.themeAccent)
                                        font.family: root.themeLang === "editorial" ? root.themeTitleFont : root.themeMonoFont
                                        font.pixelSize: Math.round((root.themeLang === "editorial" ? 38 : 32) * root.sc)
                                        font.weight: Font.Bold; font.letterSpacing: -1
                                    }
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: String(modelData).replace(/^0?\d+\s*[·.\-:]\s*/, "")
                                    color: root.themeText; font.family: root.themeFont
                                    font.pixelSize: Math.max(9.5, Math.round(11.4 * root.sc))
                                    wrapMode: Text.WordWrap; lineHeight: 1.34
                                }
                            }
                        }
                    }
                }

                // ---------- J. CONCLUSION (KHỐI QUYẾT ĐỊNH LỚN + LỘ TRÌNH 07D / 14D / 30D) ----------
                RowLayout {
                    visible: root.currentLayout === "conclusion"
                    anchors.fill: parent
                    spacing: Math.round(16 * root.sc)

                    // Left 42%: Big Decision / Verdict Block
                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 42
                        radius: root.effRadius
                        property bool isSolidDarkBlock: root.themeLang === "editorial" || root.themeLang === "swiss" || root.themeLang === "duotone"
                        color: isSolidDarkBlock ? root.themeAccent2 : root.cardFill(false)
                        border.width: isSolidDarkBlock ? 0 : 1.5
                        border.color: root.themeAccent
                        clip: true

                        Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: Math.round(6 * root.sc); color: root.themeAccent }

                        ColumnLayout {
                            anchors.fill: parent; anchors.margins: Math.round(18 * root.sc); spacing: Math.round(10 * root.sc)
                            Text {
                                text: "QUYẾT ĐỊNH PHÊ DUYỆT  //  VERDICT"
                                color: parent.parent.isSolidDarkBlock ? "#FDE0C6" : root.themeAccent
                                font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(8.8 * root.sc)); font.weight: Font.Bold; font.letterSpacing: 0.8
                            }
                            Text {
                                Layout.fillWidth: true
                                text: slideData.conclusion || slideData.title || "Phê duyệt kế hoạch hành động 7–14–30 ngày."
                                color: parent.parent.isSolidDarkBlock ? "#FFFFFF" : root.themeText
                                font.family: root.themeLang === "editorial" ? root.themeTitleFont : root.themeFont
                                font.pixelSize: Math.round(Math.max(13, Math.min(20, 17.5 * root.sc)))
                                font.weight: Font.Bold; wrapMode: Text.WordWrap; lineHeight: 1.28
                            }
                            Item { Layout.fillHeight: true }
                            Rectangle { Layout.fillWidth: true; height: 2; color: root.themeAccent }
                            Text {
                                Layout.fillWidth: true
                                text: "MỐC HÀNH ĐỘNG: " + String((slideData.bullets || []).slice(0, 4).length) + " HẠNG MỤC TRỌNG TÂM · CHỜ XÁC NHẬN"
                                color: parent.parent.isSolidDarkBlock ? "#E5E7EB" : root.themeMuted
                                font.family: root.themeMonoFont; font.pixelSize: Math.max(7.5, Math.round(8.4 * root.sc)); font.weight: Font.Bold; wrapMode: Text.WordWrap
                            }
                        }
                    }

                    // Right 58%: Horizon 07D / 14D / 30D rows
                    ColumnLayout {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 58
                        spacing: Math.round(10 * root.sc)

                        Repeater {
                            model: (slideData.bullets || []).slice(0, 4)
                            Rectangle {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                radius: root.themeLang === "editorial" ? 0 : root.effRadius
                                color: root.themeLang === "editorial" ? "transparent" : root.cardFill(false)
                                border.width: root.themeLang === "editorial" ? 0 : 1; border.color: root.cardBorder()

                                property string hCol: index === 0 ? root.ragColor("red") : (index === 1 ? root.themeAccent : root.ragColor("green"))
                                property string hTag: index === 0 ? "07D" : (index === 1 ? "14D" : (index === 2 ? "30D" : "NOTE"))

                                Rectangle { visible: root.themeLang === "editorial"; anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: root.themeBorder }
                                Rectangle { visible: root.themeLang === "editorial"; anchors.top: parent.top; anchors.left: parent.left; width: Math.round(52 * root.sc); height: 3; color: parent.hCol }
                                Rectangle { visible: root.themeLang !== "editorial"; anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 5; color: parent.hCol }

                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: Math.round(14 * root.sc); anchors.rightMargin: Math.round(12 * root.sc); spacing: Math.round(14 * root.sc)
                                    Text {
                                        Layout.preferredWidth: Math.round(54 * root.sc)
                                        text: parent.parent.hTag; color: parent.parent.hCol
                                        font.family: root.themeMonoFont; font.pixelSize: Math.round(20 * root.sc); font.weight: Font.Bold
                                    }
                                    Text {
                                        Layout.fillWidth: true; text: String(modelData)
                                        color: root.themeText; font.family: root.themeFont
                                        font.pixelSize: Math.max(9.2, Math.round(11 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.32
                                    }
                                }
                            }
                        }
                    }
                }

                // ---------- K. APPENDIX ----------
                Rectangle {
                    visible: root.currentLayout === "appendix"
                    anchors.fill: parent; radius: root.effRadius
                    color: root.themeLang === "editorial" ? "transparent" : root.cardFill(false)
                    border.width: root.themeLang === "editorial" ? 0 : 1; border.color: root.cardBorder()
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: Math.round(10 * root.sc); spacing: Math.round(6 * root.sc)
                        Repeater {
                            model: (slideData.bullets || []).slice(0, 8)
                            RowLayout {
                                Layout.fillWidth: true; spacing: 8
                                Text { text: "▪"; color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(9, Math.round(10 * root.sc)); font.weight: Font.Bold }
                                Text { Layout.fillWidth: true; text: String(modelData); color: root.themeText; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.4, Math.round(9.4 * root.sc)); wrapMode: Text.WordWrap }
                            }
                        }
                        Item { Layout.fillHeight: true }
                    }
                }

                // ---------- L. SPEC-SHEET (THÔNG SỐ KỸ THUẬT: NAMEPLATE + NHÓM THÔNG SỐ + ĐIỀU KIỆN VẬN HÀNH) ----------
                ColumnLayout {
                    id: specSheetRoot
                    visible: root.currentLayout === "spec-sheet"
                    anchors.fill: parent
                    spacing: Math.round(9 * root.sc)

                    property var metaList: {
                        var m = slideData.spec_meta || ({})
                        var labels = { model: "MODEL / MÃ MÁY", serial: "SỐ SERI", standard: "TIÊU CHUẨN", power: "NGUỒN / CÔNG SUẤT", protection: "CẤP BẢO VỆ", manufacturer: "NHÀ SẢN XUẤT", date: "NGÀY NGHIỆM THU" }
                        var out = []
                        var keys = Object.keys(m)
                        for (var i = 0; i < Math.min(5, keys.length); i++) {
                            var k = keys[i]
                            if (String(m[k] || "").trim().length > 0) out.push({ k: labels[k.toLowerCase()] || k.toUpperCase(), v: String(m[k]) })
                        }
                        return out
                    }

                    RowLayout {
                        visible: specSheetRoot.metaList.length > 0
                        Layout.fillWidth: true
                        Layout.fillHeight: false
                        Layout.preferredHeight: Math.round(44 * root.sc)
                        Layout.maximumHeight: Math.round(48 * root.sc)
                        spacing: Math.round(8 * root.sc)
                        Repeater {
                            model: specSheetRoot.metaList
                            Rectangle {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                radius: root.themeLang === "swiss" ? 0 : Math.min(6, root.effRadius)
                                color: root.themeLang === "editorial" ? root.cardFill(false) : root.cardFill(true)
                                border.width: 1; border.color: (root.themeLang === "blueprint" && index === 0) ? root.themeAccent : root.cardBorder()
                                Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 3.5; color: index === 0 ? root.themeAccent : root.themeAccent2 }
                                ColumnLayout {
                                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 8; spacing: 1
                                    Text { text: modelData.k; color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: Math.max(7, Math.round(7.6 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight }
                                    Text { text: modelData.v; color: root.themeText; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.8, Math.round(10.2 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight }
                                }
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true; Layout.fillHeight: true
                        spacing: Math.round(12 * root.sc)
                        Repeater {
                            model: (slideData.spec_groups || []).slice(0, 3)
                            Rectangle {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                radius: root.themeLang === "editorial" ? 0 : root.effRadius
                                color: root.themeLang === "editorial" ? "transparent" : root.cardFill(false)
                                border.width: root.themeLang === "editorial" ? 0 : 1
                                border.color: root.themeLang === "duotone" ? root.themeAccent2 : root.cardBorder()
                                clip: true

                                ColumnLayout {
                                    anchors.fill: parent; spacing: 0
                                    Rectangle {
                                        Layout.fillWidth: true; height: Math.round(30 * root.sc)
                                        color: (root.themeLang === "swiss" || root.themeLang === "duotone") ? root.themeAccent2 : (root.themeLang === "editorial" ? "transparent" : root.cardFill(true))
                                        Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 3; color: index === 0 ? root.themeAccent : root.themeAccent2 }
                                        Text {
                                            anchors.fill: parent; anchors.leftMargin: root.themeLang === "editorial" ? 2 : 10; anchors.rightMargin: 10; verticalAlignment: Text.AlignVCenter
                                            text: "0" + (index + 1) + " // " + String(modelData.group || "THÔNG SỐ").toUpperCase()
                                            color: (root.themeLang === "swiss" || root.themeLang === "duotone") ? "#FFFFFF" : (root.themeLang === "editorial" ? root.themeText : root.themeAccent)
                                            font.family: root.themeMonoFont; font.pixelSize: Math.max(8.2, Math.round(9.4 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight
                                        }
                                        Rectangle { anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: root.themeLang === "editorial" ? 2 : 1; color: root.themeLang === "editorial" ? root.themeAccent : root.themeBorder }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 0
                                        Repeater {
                                            model: (modelData.items || []).slice(0, 7)
                                            Rectangle {
                                                Layout.fillWidth: true; Layout.fillHeight: true; Layout.maximumHeight: Math.round(44 * root.sc)
                                                color: (index % 2 === 1 && root.themeLang !== "editorial") ? DesignTokens.withAlpha(root.themeSurfaceAlt, 0.50) : "transparent"
                                                RowLayout {
                                                    anchors.fill: parent; anchors.leftMargin: root.themeLang === "editorial" ? 2 : 10; anchors.rightMargin: 10; spacing: 8
                                                    Text { Layout.fillWidth: true; text: modelData.name || ""; color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.4, Math.round(9.6 * root.sc)); elide: Text.ElideRight }
                                                    ColumnLayout {
                                                        spacing: 0
                                                        Text {
                                                            Layout.alignment: Qt.AlignRight
                                                            text: String(modelData.value || "—") + (modelData.unit ? (" " + modelData.unit) : "")
                                                            color: index === 0 ? root.themeAccent : root.themeText
                                                            font.family: root.themeMonoFont; font.pixelSize: Math.max(8.8, Math.round(10.0 * root.sc)); font.weight: Font.Bold
                                                        }
                                                        Text {
                                                            visible: Boolean(modelData.note)
                                                            Layout.alignment: Qt.AlignRight
                                                            text: modelData.note || ""; color: root.themeMuted; font.family: root.themeFont; font.pixelSize: Math.max(7.0, Math.round(7.8 * root.sc))
                                                        }
                                                    }
                                                }
                                                Rectangle { anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: root.themeBorder; opacity: 0.45 }
                                            }
                                        }
                                        Item { Layout.fillHeight: true }
                                    }
                                }
                            }
                        }
                    }

                    Rectangle {
                        visible: (slideData.bullets || []).length > 0
                        Layout.fillWidth: true; implicitHeight: Math.round(38 * root.sc)
                        radius: root.themeLang === "editorial" ? 0 : root.effRadius
                        color: root.themeLang === "editorial" ? "transparent" : root.cardFill(true)
                        border.width: root.themeLang === "editorial" ? 0 : 1; border.color: root.cardBorder()
                        Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 4; color: root.themeAccent }
                        Text {
                            anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 10; verticalAlignment: Text.AlignVCenter
                            text: (slideData.bullets || []).slice(0, 2).join("   ·   ")
                            color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.2, Math.round(9.4 * root.sc)); wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                        }
                    }
                }

                // ---------- M. SYSTEM-DIAGRAM (SƠ ĐỒ KHỐI HỆ THỐNG + MŨI TÊN + NHÃN TÍN HIỆU) ----------
                ColumnLayout {
                    id: sysDiagRoot
                    visible: root.currentLayout === "system-diagram"
                    anchors.fill: parent
                    spacing: Math.round(9 * root.sc)

                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true
                        radius: root.effRadius
                        color: root.cardFill(false)
                        border.width: 1; border.color: root.themeLang === "blueprint" ? root.themeAccent : root.cardBorder()

                        Canvas {
                            id: diagramCanvas
                            anchors.fill: parent
                            anchors.margins: Math.round(8 * root.sc)
                            property var dgmObj: slideData.diagram || null
                            property string lang: root.themeLang
                            property string acc: root.themeAccent
                            property string acc2: root.themeAccent2
                            property string txt: root.themeText
                            property string muted: root.themeMuted
                            property string bdr: root.themeBorder
                            property string surf: root.themeSurface
                            property string surfAlt: root.themeSurfaceAlt
                            property string sansF: root.themeFont
                            property string monoF: root.themeMonoFont
                            property bool isLight: root.themeIsLight
                            onDgmObjChanged: requestPaint()
                            onLangChanged: requestPaint()
                            onWidthChanged: requestPaint()
                            onHeightChanged: requestPaint()

                            onPaint: {
                                var ctx = getContext("2d"); ctx.reset()
                                var d = dgmObj
                                if (!d || !d.nodes || d.nodes.length === 0) return
                                var w = width, h = height
                                var qSans = '"' + sansF + '"', qMono = '"' + monoF + '"'

                                if (d.title) {
                                    ctx.fillStyle = acc; ctx.font = "700 10px " + qMono
                                    ctx.fillText(String(d.title).toUpperCase(), 6, 13)
                                }

                                var nodes = d.nodes.slice(0, 6)
                                var edges = d.edges || []
                                var maxR = 0, maxC = 0
                                for (var i = 0; i < nodes.length; i++) {
                                    var r0 = Number(nodes[i].row !== undefined ? nodes[i].row : Math.floor(i / 3))
                                    var c0 = Number(nodes[i].col !== undefined ? nodes[i].col : (i % 3))
                                    if (r0 > maxR) maxR = r0
                                    if (c0 > maxC) maxC = c0
                                }
                                var nRows = Math.max(1, Math.min(2, maxR + 1))
                                var nCols = Math.max(1, Math.min(3, maxC + 1))
                                var padX = 16, padTop = 28, padBot = 14
                                var gapX = Math.max(58, w * 0.088), gapY = nRows === 2 ? Math.max(46, h * 0.16) : 14
                                var boxW = (w - 2 * padX - gapX * (nCols - 1)) / nCols
                                var boxH = Math.min(108, (h - padTop - padBot - gapY * (nRows - 1)) / nRows)
                                var totalH = nRows * boxH + (nRows - 1) * gapY
                                var startY = padTop + Math.max(0, (h - padTop - padBot - totalH) / 2)

                                var posMap = {}
                                for (var ni = 0; ni < nodes.length; ni++) {
                                    var nd = nodes[ni]
                                    var ri = Math.max(0, Math.min(nRows - 1, Number(nd.row !== undefined ? nd.row : Math.floor(ni / nCols))))
                                    var ci = Math.max(0, Math.min(nCols - 1, Number(nd.col !== undefined ? nd.col : (ni % nCols))))
                                    var nx = padX + ci * (boxW + gapX)
                                    var ny = startY + ri * (boxH + gapY)
                                    posMap[String(nd.id || ("N" + (ni + 1)))] = { x: nx, y: ny, w: boxW, h: boxH }
                                }

                                function sigColor(sig) {
                                    var s = String(sig || "").toLowerCase()
                                    if (s === "control") return acc2
                                    if (s === "feedback" || s === "sensor") return isLight ? "#147236" : "#34D399"
                                    if (s === "data") return muted
                                    return acc
                                }
                                function drawArrowHead(x, y, ang, col) {
                                    var sz = 7.5
                                    ctx.fillStyle = col
                                    ctx.beginPath()
                                    ctx.moveTo(x, y)
                                    ctx.lineTo(x - sz * Math.cos(ang - Math.PI / 6), y - sz * Math.sin(ang - Math.PI / 6))
                                    ctx.lineTo(x - sz * Math.cos(ang + Math.PI / 6), y - sz * Math.sin(ang + Math.PI / 6))
                                    ctx.closePath(); ctx.fill()
                                }

                                for (var ei = 0; ei < edges.length; ei++) {
                                    var ed = edges[ei]
                                    var p1 = posMap[String(ed.from)], p2 = posMap[String(ed.to)]
                                    if (!p1 || !p2) continue
                                    var col = sigColor(ed.signal)
                                    var sameRow = Math.abs(p1.y - p2.y) < 12
                                    var sameCol = Math.abs(p1.x - p2.x) < 12
                                    var sx, sy, ex, ey, lx, ly
                                    if (sameRow) {
                                        sy = p1.y + p1.h * 0.5; ey = sy
                                        if (p2.x > p1.x) { sx = p1.x + p1.w; ex = p2.x } else { sx = p1.x; ex = p2.x + p2.w }
                                        lx = (sx + ex) / 2; ly = sy - 11
                                    } else if (sameCol) {
                                        sx = p1.x + p1.w * 0.5; ex = sx
                                        if (p2.y > p1.y) { sy = p1.y + p1.h; ey = p2.y } else { sy = p1.y; ey = p2.y + p2.h }
                                        lx = sx + 6; ly = (sy + ey) / 2 + 3
                                    } else {
                                        sx = p1.x + p1.w * 0.5; sy = p1.y + p1.h * 0.5
                                        ex = p2.x + p2.w * 0.5; ey = p2.y + p2.h * 0.5
                                        lx = (sx + ex) / 2; ly = (sy + ey) / 2 - 8
                                    }
                                    ctx.strokeStyle = col; ctx.lineWidth = 2.2
                                    ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(ex, ey); ctx.stroke()
                                    drawArrowHead(ex, ey, Math.atan2(ey - sy, ex - sx), col)

                                    if (ed.label) {
                                        var lbl = String(ed.label).slice(0, 22)
                                        ctx.font = "700 8.5px " + qMono
                                        var tw = ctx.measureText(lbl).width
                                        var bx = sameRow ? (lx - tw / 2 - 4) : (lx - 2)
                                        var by = sameRow ? (ly - 9) : (ly - 9)
                                        ctx.fillStyle = surf; ctx.fillRect(bx, by, tw + 8, 13)
                                        ctx.strokeStyle = col; ctx.lineWidth = 0.8; ctx.strokeRect(bx, by, tw + 8, 13)
                                        ctx.fillStyle = col
                                        ctx.fillText(lbl, bx + 4, by + 9.5)
                                    }
                                }

                                for (var nj = 0; nj < nodes.length; nj++) {
                                    var node = nodes[nj]
                                    var b = posMap[String(node.id || ("N" + (nj + 1)))]
                                    if (!b) continue
                                    var rCol = root.ragColor(node.rag)
                                    ctx.fillStyle = (lang === "blueprint") ? surfAlt : surf
                                    ctx.fillRect(b.x, b.y, b.w, b.h)
                                    ctx.strokeStyle = (node.group === "control" || node.group === "power") ? acc : bdr
                                    ctx.lineWidth = 1.6
                                    ctx.strokeRect(b.x, b.y, b.w, b.h)
                                    ctx.fillStyle = rCol; ctx.fillRect(b.x, b.y, b.w, 4)
                                    ctx.beginPath(); ctx.arc(b.x + b.w - 11, b.y + 15, 4, 0, Math.PI * 2); ctx.fillStyle = rCol; ctx.fill()
                                    ctx.fillStyle = acc; ctx.font = "700 9px " + qMono
                                    ctx.fillText(String(node.code || "").slice(0, 18), b.x + 10, b.y + 18)
                                    ctx.fillStyle = txt; ctx.font = "700 12px " + qSans
                                    ctx.fillText(String(node.label || "").slice(0, 26), b.x + 10, b.y + 39)
                                    ctx.fillStyle = muted; ctx.font = (lang === "blueprint" ? "500 9.5px " + qMono : "500 9.5px " + qSans)
                                    var subStr = String(node.sub || "")
                                    if (subStr.length > 30) {
                                        var sp = subStr.lastIndexOf(" ", 30)
                                        if (sp < 12) sp = 30
                                        ctx.fillText(subStr.slice(0, sp), b.x + 10, b.y + 58)
                                        ctx.fillText(subStr.slice(sp).trim().slice(0, 32), b.x + 10, b.y + 72)
                                    } else {
                                        ctx.fillText(subStr, b.x + 10, b.y + 59)
                                    }
                                }
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true; implicitHeight: Math.round(46 * root.sc)
                        radius: root.themeLang === "editorial" ? 0 : root.effRadius
                        color: root.themeLang === "editorial" ? "transparent" : root.cardFill(true)
                        border.width: root.themeLang === "editorial" ? 0 : 1; border.color: root.cardBorder()
                        Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 4; color: root.themeAccent }
                        ColumnLayout {
                            anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 10; anchors.topMargin: 5; anchors.bottomMargin: 5; spacing: 2
                            RowLayout {
                                spacing: 14
                                Row { spacing: 5; Rectangle { width: 10; height: 4; anchors.verticalCenter: parent.verticalCenter; color: root.themeAccent } Text { text: "Động lực / Thủy lực"; color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: Math.max(7.2, Math.round(8.0 * root.sc)); font.weight: Font.Bold } }
                                Row { spacing: 5; Rectangle { width: 10; height: 4; anchors.verticalCenter: parent.verticalCenter; color: root.themeAccent2 } Text { text: "Lệnh điều khiển PID"; color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: Math.max(7.2, Math.round(8.0 * root.sc)); font.weight: Font.Bold } }
                                Row { spacing: 5; Rectangle { width: 10; height: 4; anchors.verticalCenter: parent.verticalCenter; color: root.ragColor("green") } Text { text: "Phản hồi cảm biến"; color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: Math.max(7.2, Math.round(8.0 * root.sc)); font.weight: Font.Bold } }
                            }
                            Text {
                                Layout.fillWidth: true
                                text: (slideData.bullets || []).slice(0, 2).join("  ·  ") || "Vòng điều khiển kín PID 2 ms tích hợp khóa liên động an toàn (Safety PLC)."
                                color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.2, Math.round(9.4 * root.sc)); elide: Text.ElideRight
                            }
                        }
                    }
                }

                // ---------- N. MEASUREMENT (KẾT QUẢ ĐO & BIỂU ĐỒ DUNG SAI NGANG: GIÁ TRỊ ĐO VS LSL/USL) ----------
                ColumnLayout {
                    id: measRoot
                    visible: root.currentLayout === "measurement"
                    anchors.fill: parent
                    spacing: Math.round(8 * root.sc)

                    property var items: (slideData.measurements || []).slice(0, 6)
                    property int nOk: { var c = 0; for (var i = 0; i < items.length; i++) if (String(items[i].rag || "").toLowerCase() === "green") c++; return c }
                    property int nWarn: { var c = 0; for (var i = 0; i < items.length; i++) if (String(items[i].rag || "").toLowerCase() === "amber") c++; return c }
                    property int nFail: { var c = 0; for (var i = 0; i < items.length; i++) if (String(items[i].rag || "").toLowerCase() === "red") c++; return c }

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: false
                        Layout.preferredHeight: Math.round(42 * root.sc)
                        Layout.maximumHeight: Math.round(46 * root.sc)
                        spacing: Math.round(8 * root.sc)
                        Repeater {
                            model: [
                                { k: "TỔNG PHÉP ĐO", v: String(measRoot.items.length) + " thông số", c: root.themeAccent, bg: root.cardFill(false) },
                                { k: "ĐẠT CHUẨN", v: measRoot.nOk + "/" + Math.max(1, measRoot.items.length) + " (" + Math.round(100 * measRoot.nOk / Math.max(1, measRoot.items.length)) + "%)", c: root.ragColor("green"), bg: root.ragTint("green", root.themeIsLight) },
                                { k: "CẢNH BÁO SÁT BIÊN", v: String(measRoot.nWarn) + " mục", c: root.ragColor("amber"), bg: root.ragTint("amber", root.themeIsLight) },
                                { k: "KHÔNG ĐẠT (VƯỢT GIỚI HẠN)", v: String(measRoot.nFail) + " mục", c: root.ragColor("red"), bg: root.ragTint("red", root.themeIsLight) }
                            ]
                            Rectangle {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                radius: root.themeLang === "swiss" ? 0 : Math.min(6, root.effRadius)
                                color: modelData.bg; border.width: 1; border.color: root.cardBorder()
                                Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 3.5; color: modelData.c }
                                ColumnLayout {
                                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 8; spacing: 1
                                    Text { text: modelData.k; color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: Math.max(6.8, Math.round(7.4 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight }
                                    Text { text: modelData.v; color: root.themeText; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.8, Math.round(10.2 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight }
                                }
                            }
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true; Layout.fillHeight: true
                        spacing: Math.round(6 * root.sc)
                        Repeater {
                            model: measRoot.items
                            Rectangle {
                                Layout.fillWidth: true; Layout.fillHeight: true; Layout.maximumHeight: Math.round(56 * root.sc)
                                radius: root.themeLang === "swiss" ? 0 : Math.min(6, root.effRadius)
                                color: root.cardFill(false)
                                border.width: String(modelData.rag) === "red" ? 1.5 : 1
                                border.color: String(modelData.rag) === "red" ? root.ragColor("red") : root.cardBorder()
                                Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 4; color: root.ragColor(modelData.rag) }

                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 10; spacing: Math.round(10 * root.sc)

                                    ColumnLayout {
                                        Layout.preferredWidth: Math.round(190 * root.sc); Layout.fillWidth: true; Layout.maximumWidth: Math.round(230 * root.sc); spacing: 1
                                        Text { Layout.fillWidth: true; text: modelData.name || ""; color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.6, Math.round(9.8 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight }
                                        Text { visible: Boolean(modelData.note); Layout.fillWidth: true; text: modelData.note || ""; color: root.themeMuted; font.family: root.themeFont; font.pixelSize: Math.max(7.4, Math.round(8.2 * root.sc)); elide: Text.ElideRight }
                                    }

                                    Canvas {
                                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: Math.round(310 * root.sc)
                                        property var item: modelData
                                        property string acc: root.themeAccent
                                        property string muted: root.themeMuted
                                        property string bdr: root.themeBorder
                                        property string surfAlt: root.themeSurfaceAlt
                                        property bool isLight: root.themeIsLight
                                        property string monoF: root.themeMonoFont
                                        onItemChanged: requestPaint()
                                        onWidthChanged: requestPaint()
                                        onHeightChanged: requestPaint()
                                        onPaint: {
                                            var ctx = getContext("2d"); ctx.reset()
                                            var w = width, h = height
                                            var lsl = Number(item.lsl !== undefined ? item.lsl : 0)
                                            var usl = Number(item.usl !== undefined ? item.usl : 100)
                                            var val = Number(item.value !== undefined ? item.value : 0)
                                            var nom = (item.nominal !== undefined && item.nominal !== null) ? Number(item.nominal) : (lsl + usl) / 2.0
                                            var span = Math.max(0.0001, usl - lsl)
                                            var domLo = lsl - span * 0.22, domHi = usl + span * 0.22, domSpan = domHi - domLo
                                            function px(v) { return Math.max(8, Math.min(w - 8, ((v - domLo) / domSpan) * w)) }

                                            var ty = h * 0.52, th = Math.max(10, Math.min(14, h * 0.28))
                                            ctx.fillStyle = surfAlt; ctx.fillRect(6, ty, w - 12, th)
                                            ctx.strokeStyle = bdr; ctx.lineWidth = 1; ctx.strokeRect(6, ty, w - 12, th)
                                            var sx1 = px(lsl), sx2 = px(usl)
                                            ctx.fillStyle = isLight ? "#D1FAE5" : "rgba(52,211,153,0.22)"
                                            ctx.fillRect(sx1, ty, Math.max(6, sx2 - sx1), th)
                                            ctx.fillStyle = muted; ctx.fillRect(sx1 - 1, ty - 4, 2, th + 8); ctx.fillRect(sx2 - 1, ty - 4, 2, th + 8)
                                            var nx = px(nom)
                                            ctx.fillStyle = acc; ctx.fillRect(nx - 1, ty - 3, 2, th + 6)
                                            var vx = px(val)
                                            var mCol = root.ragColor(item.rag)
                                            ctx.beginPath(); ctx.arc(vx, ty + th / 2, 6.5, 0, Math.PI * 2)
                                            ctx.fillStyle = mCol; ctx.fill()
                                            ctx.lineWidth = 1.8; ctx.strokeStyle = "#FFFFFF"; ctx.stroke()
                                            ctx.font = '700 8px "' + monoF + '"'
                                            ctx.fillStyle = muted; ctx.textAlign = "left"; ctx.fillText("LSL " + lsl, 6, ty - 6)
                                            ctx.fillStyle = acc; ctx.textAlign = "center"; ctx.fillText("NOM " + nom, w / 2, ty - 6)
                                            ctx.fillStyle = muted; ctx.textAlign = "right"; ctx.fillText("USL " + usl + (item.unit ? (" " + item.unit) : ""), w - 6, ty - 6)
                                            ctx.textAlign = "left"
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.preferredWidth: Math.round(108 * root.sc); spacing: 1
                                        Text {
                                            Layout.alignment: Qt.AlignRight
                                            text: String(modelData.value) + (modelData.unit ? (" " + modelData.unit) : "")
                                            color: root.themeText; font.family: root.themeMonoFont; font.pixelSize: Math.max(9.5, Math.round(11.4 * root.sc)); font.weight: Font.Bold
                                        }
                                        Text {
                                            Layout.alignment: Qt.AlignRight
                                            text: "[" + modelData.lsl + " .. " + modelData.usl + "]"
                                            color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: Math.max(7.2, Math.round(8.0 * root.sc))
                                        }
                                    }
                                    Rectangle {
                                        Layout.preferredWidth: Math.round(78 * root.sc); height: Math.round(21 * root.sc)
                                        radius: root.themeLang === "swiss" ? 0 : 4
                                        color: root.ragTint(modelData.rag, root.themeIsLight)
                                        border.width: 1; border.color: root.ragColor(modelData.rag)
                                        Text {
                                            anchors.centerIn: parent
                                            text: String(modelData.status || root.ragLabel(modelData.rag))
                                            color: root.ragColor(modelData.rag); font.family: root.themeMonoFont
                                            font.pixelSize: Math.max(7.0, Math.round(8.0 * root.sc)); font.weight: Font.Bold
                                        }
                                    }
                                }
                            }
                        }
                        Item { Layout.fillHeight: true }
                    }

                    Rectangle {
                        visible: (slideData.bullets || []).length > 0
                        Layout.fillWidth: true; implicitHeight: Math.round(34 * root.sc)
                        radius: root.themeLang === "editorial" ? 0 : root.effRadius
                        color: root.themeLang === "editorial" ? "transparent" : root.cardFill(true)
                        border.width: root.themeLang === "editorial" ? 0 : 1; border.color: root.cardBorder()
                        Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 4; color: root.themeAccent }
                        Text { anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 10; verticalAlignment: Text.AlignVCenter; text: (slideData.bullets || [])[0] || ""; color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.2, Math.round(9.4 * root.sc)); elide: Text.ElideRight }
                    }
                }

                // ---------- O. TOLERANCE-TABLE & P. FMEA (BẢNG ĐẶC TÍNH DUNG SAI & FMEA-LITE KỸ THUẬT) ----------
                ColumnLayout {
                    id: techTableRoot
                    visible: root.currentLayout === "tolerance-table" || root.currentLayout === "fmea"
                    anchors.fill: parent
                    spacing: Math.round(8 * root.sc)

                    property bool isFmea: root.currentLayout === "fmea"
                    property var rawItems: isFmea ? (slideData.fmea_items || []).slice(0, 7) : (slideData.tolerances || []).slice(0, 9)
                    property var headers: isFmea
                                          ? ["Mã", "Dạng lỗi kỹ thuật", "Nguyên nhân gốc", "Mức độ / RPN", "Biện pháp kỹ thuật", "Chủ trì"]
                                          : ["Mã", "Đặc tính / Hạng mục đo", "Danh định", "LSL .. USL", "Đo thực", "Độ lệch", "Kết luận"]
                    property var rows: {
                        var out = []
                        for (var i = 0; i < rawItems.length; i++) {
                            var it = rawItems[i]
                            if (isFmea) {
                                out.push([it.id || ("FM-0" + (i + 1)), it.failure || "", it.cause || "", it.severity || "", it.mitigation || "", it.owner || ""])
                            } else {
                                var u = it.unit ? (" " + it.unit) : ""
                                out.push([it.code || ("D" + (i + 1)), it.feature || "", String(it.nominal || "") + u, String(it.lsl || "") + " .. " + String(it.usl || "") + u, String(it.actual || "") + u, String(it.deviation || "") + u, String(it.status || "ĐẠT").toUpperCase()])
                            }
                        }
                        return out
                    }
                    property int cntGreen: { var c = 0; for (var i = 0; i < rawItems.length; i++) if (String(rawItems[i].rag || "").toLowerCase() === "green") c++; return c }
                    property int cntAmber: { var c = 0; for (var i = 0; i < rawItems.length; i++) if (String(rawItems[i].rag || "").toLowerCase() === "amber") c++; return c }
                    property int cntRed: { var c = 0; for (var i = 0; i < rawItems.length; i++) if (String(rawItems[i].rag || "").toLowerCase() === "red") c++; return c }
                    property int hdrH: Math.round(28 * root.sc)
                    property int rowH: {
                        var cnt = Math.max(1, rows.length)
                        var avail = Math.max(22 * cnt, techTableRoot.height - hdrH - Math.round(108 * root.sc))
                        return Math.max(Math.round(24 * root.sc), Math.min(Math.round(44 * root.sc), Math.floor(avail / cnt)))
                    }
                    function colW(ci) {
                        var w = isFmea ? [8, 20, 22, 15, 24, 11] : [6, 26, 12, 18, 13, 12, 13]
                        return ci < w.length ? w[ci] : 14
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: false
                        Layout.preferredHeight: Math.round(42 * root.sc)
                        Layout.maximumHeight: Math.round(46 * root.sc)
                        spacing: Math.round(8 * root.sc)
                        Repeater {
                            model: techTableRoot.isFmea
                                   ? [
                                       { k: "TỔNG DẠNG LỖI (FMEA)", v: String(techTableRoot.rawItems.length) + " dạng lỗi", c: root.themeAccent, bg: root.cardFill(false) },
                                       { k: "MỨC CAO (RPN ≥ 120)", v: String(techTableRoot.cntRed) + " ưu tiên chặn", c: root.ragColor("red"), bg: root.ragTint("red", root.themeIsLight) },
                                       { k: "MỨC TRUNG BÌNH", v: String(techTableRoot.cntAmber) + " cần giám sát", c: root.ragColor("amber"), bg: root.ragTint("amber", root.themeIsLight) },
                                       { k: "MỨC THẤP / ỔN ĐỊNH", v: String(techTableRoot.cntGreen) + " đã kiểm soát", c: root.ragColor("green"), bg: root.ragTint("green", root.themeIsLight) }
                                     ]
                                   : [
                                       { k: "HẠNG MỤC DUNG SAI", v: String(techTableRoot.rawItems.length) + " kích thước kiểm", c: root.themeAccent, bg: root.cardFill(false) },
                                       { k: "ĐẠT DUNG SAI", v: techTableRoot.cntGreen + "/" + Math.max(1, techTableRoot.rawItems.length) + " đạt chuẩn", c: root.ragColor("green"), bg: root.ragTint("green", root.themeIsLight) },
                                       { k: "VƯỢT DUNG SAI (CẦN CĂN CHỈNH)", v: String(techTableRoot.cntRed) + " không đạt", c: root.ragColor("red"), bg: root.ragTint("red", root.themeIsLight) }
                                     ]
                            Rectangle {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                radius: root.themeLang === "swiss" ? 0 : Math.min(6, root.effRadius)
                                color: modelData.bg; border.width: 1; border.color: root.cardBorder()
                                Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 3.5; color: modelData.c }
                                ColumnLayout {
                                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 8; spacing: 1
                                    Text { text: modelData.k; color: root.themeMuted; font.family: root.themeMonoFont; font.pixelSize: Math.max(6.8, Math.round(7.4 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight }
                                    Text { text: modelData.v; color: root.themeText; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.8, Math.round(10.0 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight }
                                }
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: techTableRoot.hdrH + techTableRoot.rows.length * techTableRoot.rowH + 2
                        radius: root.themeLang === "glass" ? Math.round(10 * root.sc) : (root.themeLang === "swiss" ? 0 : Math.min(4, root.effRadius))
                        color: root.cardFill(false)
                        border.width: root.themeLang === "editorial" ? 0 : 1
                        border.color: root.themeLang === "duotone" ? root.themeAccent2 : root.cardBorder()
                        clip: true

                        ColumnLayout {
                            anchors.fill: parent; spacing: 0
                            Rectangle {
                                Layout.fillWidth: true; Layout.preferredHeight: techTableRoot.hdrH
                                color: root.tableHeaderBg()
                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; spacing: 12
                                    Repeater {
                                        model: techTableRoot.headers
                                        Item {
                                            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: techTableRoot.colW(index)
                                            Text {
                                                anchors.fill: parent; verticalAlignment: Text.AlignVCenter
                                                horizontalAlignment: (!techTableRoot.isFmea && (index === 2 || index === 4 || index === 5)) ? Text.AlignRight : ((!techTableRoot.isFmea && index === 3) ? Text.AlignHCenter : Text.AlignLeft)
                                                text: (root.themeLang === "swiss" || root.themeLang === "duotone" || root.themeLang === "blueprint") ? String(modelData).toUpperCase() : String(modelData)
                                                color: root.tableHeaderFg(index); font.family: root.themeLang === "blueprint" ? root.themeMonoFont : root.themeFont
                                                font.pixelSize: Math.max(7.8, Math.round(9.0 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight
                                            }
                                        }
                                    }
                                }
                                Rectangle { anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: root.themeLang === "editorial" ? 2 : 1; color: root.themeLang === "editorial" ? root.themeText : root.themeBorder }
                            }

                            Repeater {
                                model: techTableRoot.rows
                                Rectangle {
                                    Layout.fillWidth: true; Layout.preferredHeight: techTableRoot.rowH
                                    property int rIdx: index
                                    property string rRag: (rIdx < techTableRoot.rawItems.length && techTableRoot.rawItems[rIdx].rag) ? String(techTableRoot.rawItems[rIdx].rag).toLowerCase() : "green"
                                    property bool isRed: rRag === "red"
                                    color: isRed
                                           ? (root.themeLang === "duotone" ? "#FDE3D2" : Qt.rgba(0.94, 0.27, 0.27, root.themeIsLight ? 0.11 : 0.16))
                                           : (rIdx % 2 === 0 ? root.cardFill(false) : root.cardFill(true))
                                    Rectangle { visible: parent.isRed; anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 4; color: root.ragColor("red") }

                                    RowLayout {
                                        anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; spacing: 12
                                        Repeater {
                                            model: modelData
                                            Item {
                                                Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: techTableRoot.colW(index)
                                                property string cStr: String(modelData)
                                                property bool isBadge: (!techTableRoot.isFmea && index === 6) || (techTableRoot.isFmea && index === 3)
                                                property bool isRightNum: !techTableRoot.isFmea && (index === 2 || index === 4 || index === 5)
                                                property bool isCenterRange: !techTableRoot.isFmea && index === 3

                                                Rectangle {
                                                    visible: parent.isBadge; anchors.verticalCenter: parent.verticalCenter
                                                    height: Math.round(18 * root.sc); radius: root.themeLang === "swiss" ? 0 : 4
                                                    implicitWidth: Math.min(parent.width, techStLbl.implicitWidth + 10)
                                                    color: root.ragTint(parent.parent.parent.rRag, root.themeIsLight)
                                                    Text {
                                                        id: techStLbl; anchors.centerIn: parent; text: parent.parent.cStr
                                                        color: root.ragColor(parent.parent.parent.parent.rRag)
                                                        font.family: root.themeMonoFont; font.pixelSize: Math.max(7.0, Math.round(8.0 * root.sc)); font.weight: Font.Bold; elide: Text.ElideRight
                                                    }
                                                }
                                                Text {
                                                    visible: !parent.isBadge; anchors.fill: parent; verticalAlignment: Text.AlignVCenter
                                                    horizontalAlignment: parent.isRightNum ? Text.AlignRight : (parent.isCenterRange ? Text.AlignHCenter : Text.AlignLeft)
                                                    text: parent.cStr
                                                    color: index === 0 ? root.themeAccent : root.themeText
                                                    font.family: (index === 0 || parent.isRightNum || (!techTableRoot.isFmea && index === 3) || root.themeLang === "blueprint") ? root.themeMonoFont : root.themeFont
                                                    font.pixelSize: Math.max(8.0, Math.round(9.3 * root.sc))
                                                    font.weight: (index === 0 || (!techTableRoot.isFmea && index === 4)) ? Font.Bold : Font.Normal
                                                    wrapMode: parent.isRightNum ? Text.NoWrap : Text.WordWrap; maximumLineCount: 2; lineHeight: 1.15; elide: Text.ElideRight
                                                }
                                            }
                                        }
                                    }
                                    Rectangle { anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: root.themeBorder; opacity: 0.5 }
                                }
                            }
                        }
                    }

                    Rectangle {
                        visible: (slideData.bullets || []).length > 0
                        Layout.fillWidth: true; implicitHeight: Math.round(38 * root.sc)
                        radius: root.themeLang === "editorial" ? 0 : root.effRadius
                        color: root.themeLang === "editorial" ? "transparent" : root.cardFill(true)
                        border.width: root.themeLang === "editorial" ? 0 : 1; border.color: root.cardBorder()
                        Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 4; color: root.themeAccent }
                        Text { anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 10; verticalAlignment: Text.AlignVCenter; text: (slideData.bullets || []).slice(0, 2).join("   ·   "); color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.0, Math.round(9.2 * root.sc)); wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                    }
                    Item { Layout.fillHeight: true }
                }

                // ---------- Q. TECH-CONCLUSION (KẾT LUẬN KỸ THUẬT: ĐẠT CHUẨN / KHUYẾN NGHỊ / GIỚI HẠN ÁP DỤNG) ----------
                RowLayout {
                    id: techConclRoot
                    visible: root.currentLayout === "tech-conclusion"
                    anchors.fill: parent
                    spacing: Math.round(14 * root.sc)

                    property var verdictObj: slideData.tech_verdict || ({})
                    property string vRag: String(verdictObj.rag || "amber").toLowerCase()
                    property string vStatus: String(verdictObj.status || "ĐẠT CÓ ĐIỀU KIỆN").toUpperCase()
                    property var recList: (slideData.recommendations && slideData.recommendations.length > 0) ? slideData.recommendations.slice(0, 4) : (slideData.bullets || []).slice(0, 3)
                    property var limList: (slideData.limitations && slideData.limitations.length > 0) ? slideData.limitations.slice(0, 4) : ["Áp dụng trong giới hạn tải, áp suất & nhiệt độ danh định của hồ sơ nghiệm thu."]

                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 42
                        radius: root.effRadius
                        property bool isSolidDark: root.themeLang === "editorial" || root.themeLang === "swiss" || root.themeLang === "duotone"
                        color: isSolidDark ? root.themeAccent2 : root.cardFill(false)
                        border.width: isSolidDark ? 0 : 1.5; border.color: root.ragColor(techConclRoot.vRag)
                        clip: true

                        Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: Math.round(6 * root.sc); color: root.ragColor(techConclRoot.vRag) }
                        ColumnLayout {
                            anchors.fill: parent; anchors.margins: Math.round(16 * root.sc); spacing: Math.round(9 * root.sc)
                            Text {
                                text: "KẾT LUẬN NGHIỆM THU // VERDICT"
                                color: parent.parent.isSolidDark ? "#FDE0C6" : root.themeAccent
                                font.family: root.themeMonoFont; font.pixelSize: Math.max(7.8, Math.round(8.6 * root.sc)); font.weight: Font.Bold; font.letterSpacing: 0.7
                            }
                            Rectangle {
                                Layout.fillWidth: true; height: Math.round(38 * root.sc)
                                radius: root.themeLang === "swiss" ? 0 : Math.min(6, root.effRadius)
                                color: root.ragColor(techConclRoot.vRag)
                                Text {
                                    anchors.centerIn: parent; text: techConclRoot.vStatus
                                    color: (!root.themeIsLight && techConclRoot.vRag === "amber") ? "#0B101A" : "#FFFFFF"
                                    font.family: root.themeMonoFont; font.pixelSize: Math.max(11, Math.round(13.5 * root.sc)); font.weight: Font.Bold; font.letterSpacing: 0.8
                                }
                            }
                            Text {
                                visible: Boolean(techConclRoot.verdictObj.score_label)
                                Layout.fillWidth: true; text: techConclRoot.verdictObj.score_label || ""
                                color: parent.parent.isSolidDark ? "#E5E7EB" : root.themeMuted
                                font.family: root.themeMonoFont; font.pixelSize: Math.max(8.2, Math.round(9.4 * root.sc)); font.weight: Font.Bold; wrapMode: Text.WordWrap
                            }
                            Text {
                                Layout.fillWidth: true
                                text: techConclRoot.verdictObj.summary || slideData.conclusion || ""
                                color: parent.parent.isSolidDark ? "#FFFFFF" : root.themeText
                                font.family: root.themeLang === "editorial" ? root.themeTitleFont : root.themeFont
                                font.pixelSize: Math.max(10.5, Math.round(13.0 * root.sc)); font.weight: Font.Bold; wrapMode: Text.WordWrap; lineHeight: 1.32
                            }
                            Item { Layout.fillHeight: true }
                            Rectangle { Layout.fillWidth: true; height: 2; color: root.ragColor(techConclRoot.vRag) }
                            Text {
                                Layout.fillWidth: true
                                text: techConclRoot.verdictObj.signoff || "KỸ THUẬT · QA/QC · BẢO TRÌ · PHÊ DUYỆT"
                                color: parent.parent.isSolidDark ? "#E5E7EB" : root.themeMuted
                                font.family: root.themeMonoFont; font.pixelSize: Math.max(7.4, Math.round(8.2 * root.sc)); font.weight: Font.Bold
                            }
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 58
                        spacing: Math.round(10 * root.sc)

                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 55
                            radius: root.themeLang === "editorial" ? 0 : root.effRadius
                            color: root.themeLang === "editorial" ? "transparent" : root.cardFill(false)
                            border.width: root.themeLang === "editorial" ? 0 : 1; border.color: root.cardBorder()
                            Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 3.5; color: root.themeAccent }
                            ColumnLayout {
                                anchors.fill: parent; anchors.margins: Math.round(12 * root.sc); spacing: Math.round(6 * root.sc)
                                Text { text: "KHUYẾN NGHỊ KỸ THUẬT & KHẮC PHỤC"; color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.2, Math.round(9.2 * root.sc)); font.weight: Font.Bold }
                                Rectangle { Layout.fillWidth: true; height: 1; color: root.themeBorder }
                                Repeater {
                                    model: techConclRoot.recList
                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 8
                                        Text { Layout.alignment: Qt.AlignTop; text: "0" + (index + 1); color: root.themeAccent; font.family: root.themeMonoFont; font.pixelSize: Math.max(8.8, Math.round(10 * root.sc)); font.weight: Font.Bold }
                                        Text { Layout.fillWidth: true; text: String(modelData); color: root.themeText; font.family: root.themeFont; font.pixelSize: Math.max(8.8, Math.round(10.0 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.28 }
                                    }
                                }
                                Item { Layout.fillHeight: true }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 45
                            radius: root.themeLang === "editorial" ? 0 : root.effRadius
                            color: root.themeLang === "editorial" ? DesignTokens.withAlpha(root.themeSurfaceAlt, 0.55) : root.cardFill(true)
                            border.width: 1; border.color: root.ragColor(techConclRoot.vRag)
                            Rectangle { anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left; width: 4.5; color: root.ragColor(techConclRoot.vRag) }
                            ColumnLayout {
                                anchors.fill: parent; anchors.leftMargin: Math.round(14 * root.sc); anchors.rightMargin: Math.round(12 * root.sc); anchors.topMargin: Math.round(10 * root.sc); anchors.bottomMargin: Math.round(10 * root.sc); spacing: Math.round(5 * root.sc)
                                Text { text: "GIỚI HẠN ÁP DỤNG & ĐIỀU KIỆN VẬN HÀNH"; color: root.ragColor(techConclRoot.vRag); font.family: root.themeMonoFont; font.pixelSize: Math.max(8.0, Math.round(9.0 * root.sc)); font.weight: Font.Bold }
                                Repeater {
                                    model: techConclRoot.limList
                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 7
                                        Text { Layout.alignment: Qt.AlignTop; text: "▪"; color: root.ragColor(techConclRoot.vRag); font.family: root.themeMonoFont; font.pixelSize: Math.max(8.5, Math.round(9.5 * root.sc)); font.weight: Font.Bold }
                                        Text { Layout.fillWidth: true; text: String(modelData); color: root.themeText; font.family: root.themeLang === "blueprint" ? root.themeMonoFont : root.themeFont; font.pixelSize: Math.max(8.2, Math.round(9.4 * root.sc)); wrapMode: Text.WordWrap; lineHeight: 1.25 }
                                    }
                                }
                                Item { Layout.fillHeight: true }
                            }
                        }
                    }
                }
            }

            // ==================== FOOTER TINH TẾ ====================
            Rectangle { Layout.fillWidth: true; height: root.themeLang === "swiss" ? 2 : 1; color: root.themeLang === "swiss" ? "#111317" : root.themeBorder; opacity: 0.75 }
            RowLayout {
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    text: slideData.source || "Industrial Report Studio"
                    color: root.themeMuted; font.family: root.themeFont
                    font.pixelSize: Math.max(8, Math.round(8.8 * root.sc)); elide: Text.ElideRight
                }
                Text {
                    text: String(slideIndex + 1).padStart(2, "0") + " / " + String(Math.max(1, totalSlides)).padStart(2, "0")
                    color: (root.themeLang === "swiss" || root.themeLang === "blueprint") ? root.themeAccent : root.themeMuted
                    font.family: root.themeMonoFont; font.pixelSize: Math.max(8, Math.round(9.2 * root.sc)); font.weight: Font.Bold
                }
            }
        }
    }
    // ===== WYSIWYG: slide đồ họa vẽ từ đúng scene sẽ xuất PPTX =====
    Rectangle {
        id: sceneOverlay
        objectName: "sceneOverlay"
        visible: !!(slideData && slideData.scene && slideData.scene.primitives)
        width: slideFrame.width; height: slideFrame.height
        anchors.centerIn: parent
        color: visible ? slideData.scene.background : "transparent"
        radius: slideFrame.radius
        clip: true
        z: 50
        Canvas {
            id: sceneCanvas
            objectName: "sceneCanvas"
            anchors.fill: parent
            property var scene: (slideData && slideData.scene) ? slideData.scene : null
            property int sceneRevision: (slideData && slideData.scene_revision) ? slideData.scene_revision : 0
            onSceneChanged: requestPaint()
            onSceneRevisionChanged: requestPaint()
            onImageLoaded: requestPaint()
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onPaint: {
                var ctx = getContext("2d"); ctx.reset()
                if (!scene || !scene.primitives) return
                var cw = (scene.canvas && scene.canvas.w) ? scene.canvas.w : 1600.0
                var ch = (scene.canvas && scene.canvas.h) ? scene.canvas.h : 900.0
                // Một hệ số duy nhất + căn giữa: không bao giờ kéo méo khối
                // kể cả khi khung live view tạm lệch tỉ lệ khổ xuất.
                var sFit = Math.min(width / cw, height / ch)
                var sx = sFit, sy = sFit
                ctx.translate((width - cw * sFit) / 2, (height - ch * sFit) / 2)
                var fitScale = (scene.fit && scene.fit.scale) ? scene.fit.scale : 1.0
                var ptPx = scene.pt_to_px || 1.6667
                function col(hex, alpha) {
                    if (!hex) return "transparent"
                    var c = Qt.color(hex); return Qt.rgba(c.r, c.g, c.b, alpha === undefined ? 1 : alpha)
                }
                function pathPts(pts, close) {
                    ctx.beginPath()
                    for (var i = 0; i < pts.length; i++) {
                        if (i === 0) ctx.moveTo(pts[i][0] * sx, pts[i][1] * sy)
                        else ctx.lineTo(pts[i][0] * sx, pts[i][1] * sy)
                    }
                    if (close) ctx.closePath()
                }
                function arrow(tip, prev, color, lw) {
                    var ang = Math.atan2((tip[1] - prev[1]) * sy, (tip[0] - prev[0]) * sx)
                    ctx.strokeStyle = color; ctx.lineWidth = lw; ctx.beginPath()
                    for (var k = 0; k < 2; k++) {
                        var da = k === 0 ? 2.65 : -2.65
                        ctx.moveTo(tip[0] * sx, tip[1] * sy)
                        ctx.lineTo(tip[0] * sx + 20 * fitScale * sx * Math.cos(ang + da), tip[1] * sy + 20 * fitScale * sy * Math.sin(ang + da))
                    }
                    ctx.stroke()
                }
                var prims = scene.primitives
                for (var n = 0; n < prims.length; n++) {
                    var p = prims[n]
                    ctx.save()
                    if (p.rotation) {
                        ctx.translate((p.x + p.w / 2) * sx, (p.y + p.h / 2) * sy)
                        ctx.rotate(p.rotation * Math.PI / 180)
                        ctx.translate(-(p.x + p.w / 2) * sx, -(p.y + p.h / 2) * sy)
                    }
                    var fill = col(p.fill, p.alpha), line = col(p.line, p.alpha)
                    var lw = Math.max(1, (p.line_width || 1) * ptPx * sx)
                    ctx.fillStyle = fill; ctx.strokeStyle = line; ctx.lineWidth = lw
                    ctx.setLineDash(p.dash === "dash" ? [8 * sx, 6 * sx] : (p.dash === "dot" ? [2 * sx, 5 * sx] : []))
                    var x = p.x * sx, y = p.y * sy, w = p.w * sx, h = p.h * sy
                    if (p.type === "image") {
                        for (var im = 0; im < sceneImages.count; im++) {
                            var item = sceneImages.itemAt(im)
                            if (!item || item.scenePath !== String(p.path) || !isImageLoaded(item.source)) continue
                            var k = Math.min(w / item.implicitWidth, h / item.implicitHeight)
                            var dw = item.implicitWidth * k, dh = item.implicitHeight * k
                            ctx.drawImage(item.source, x + (w - dw) / 2, y + (h - dh) / 2, dw, dh)
                            break
                        }
                    }
                    else if (p.type === "rect") { if (p.fill) ctx.fillRect(x, y, w, h); if (p.line) ctx.strokeRect(x, y, w, h) }
                    else if (p.type === "round_rect") {
                        ctx.beginPath(); ctx.roundedRect(x, y, w, h, (p.radius || 14) * sx, (p.radius || 14) * sy)
                        if (p.fill) ctx.fill(); if (p.line) ctx.stroke()
                    } else if (p.type === "ellipse") {
                        ctx.beginPath(); ctx.ellipse(x, y, w, h)
                        if (p.fill) ctx.fill(); if (p.line) ctx.stroke()
                    } else if (p.type === "pie" || p.type === "donut") {
                        var cx = x + w / 2, cy = y + h / 2
                        ctx.beginPath(); ctx.moveTo(cx, cy)
                        ctx.arc(cx, cy, w / 2, p.start_angle * Math.PI / 180, (p.start_angle + p.sweep_angle) * Math.PI / 180)
                        ctx.closePath(); if (p.fill) ctx.fill()
                        if (p.type === "donut") {
                            ctx.fillStyle = scene.background; ctx.beginPath()
                            ctx.ellipse(cx - w * p.hole_ratio / 2, cy - h * p.hole_ratio / 2, w * p.hole_ratio, h * p.hole_ratio)
                            ctx.fill()
                        }
                    } else if (p.type === "polygon") { pathPts(p.points, true); if (p.fill) ctx.fill(); if (p.line) ctx.stroke() }
                    else if (p.type === "line" || p.type === "connector" || p.type === "polyline") {
                        pathPts(p.points, false); ctx.stroke()
                        if (p.arrow_end) arrow(p.points[p.points.length - 1], p.points[p.points.length - 2], line, lw)
                        if (p.arrow_start) arrow(p.points[0], p.points[1], line, lw)
                    } else if (p.type === "chart" && p.chart) {
                        var cats = p.chart.categories || [], sers = p.chart.series || []
                        var pal = p.chart.palette || ["#B5381A"]
                        var ctype = String(p.chart.type || "column").toLowerCase()
                        var hlArr = p.chart.highlight_indices || []
                        var mutedBarCol = col(p.chart.muted_bar_color || "#94A3B8", 1)
                        var useFocalHl = (sers.length === 1 && (ctype === "column" || ctype === "bar") && hlArr.length > 0)
                        var vmax = Number(p.chart.axis_max || 0)
                        if (vmax <= 0) {
                            vmax = 1
                            for (var vi = 0; vi < sers.length; vi++)
                                for (var vj = 0; vj < (sers[vi].values || []).length; vj++)
                                    vmax = Math.max(vmax, Number(sers[vi].values[vj] || 0))
                            if (p.chart.target_value !== null && p.chart.target_value !== undefined)
                                vmax = Math.max(vmax, Number(p.chart.target_value))
                            vmax *= 1.15
                        }
                        function fmtN(v) {
                            var n = Number(v || 0)
                            if (Math.abs(n - Math.round(n)) < 1e-9) return String(Math.round(n))
                            return String(parseFloat(n.toFixed(4)))
                        }
                        var cfPx = Math.round((p.chart.font_size || 11) * ptPx * sx * 10) / 10
                        var cfFam = root.canvasFamily(p.chart.font || "Calibri")
                        var showLeg = sers.length > 1 || ctype === "pie"
                        var botPad = (showLeg ? 86 : 52) * fitScale
                        var gridCol = col(p.chart.grid_color || "#CBD5E1", 0.55)
                        ctx.textBaseline = "top"

                        if (ctype === "bar" && cats.length && sers.length) {
                            var maxCatLen = 6
                            for (var mci = 0; mci < cats.length; mci++) maxCatLen = Math.max(maxCatLen, String(cats[mci]).length)
                            var lblW = Math.min(p.w * 0.30, Math.max(120 * fitScale, maxCatLen * 11 * fitScale))
                            var bpx = p.x + lblW + 14 * fitScale, bpy = p.y + 20 * fitScale
                            var bpw = p.w - lblW - 78 * fitScale, bph = p.h - botPad - 20 * fitScale
                            ctx.font = '400 ' + cfPx + 'px "' + cfFam + '"'
                            for (var bg = 0; bg < 5; bg++) {
                                var bgx = bpx + bg * bpw / 4
                                ctx.strokeStyle = gridCol; ctx.lineWidth = 1
                                ctx.beginPath(); ctx.moveTo(bgx * sx, bpy * sy); ctx.lineTo(bgx * sx, (bpy + bph) * sy); ctx.stroke()
                                ctx.fillStyle = col(p.chart.muted_color, 1)
                                var blab = fmtN(vmax * bg / 4)
                                ctx.fillText(blab, bgx * sx - ctx.measureText(blab).width / 2, (bpy + bph + 8 * fitScale) * sy)
                            }
                            var bgh = bph / cats.length
                            ctx.font = '700 ' + cfPx + 'px "' + cfFam + '"'
                            for (var bci = 0; bci < cats.length; bci++) {
                                var cyCat = bpy + bci * bgh + bgh / 2
                                var catS = String(cats[bci])
                                if (catS.length > 26) catS = catS.slice(0, 26) + "…"
                                ctx.fillStyle = col(p.chart.text_color, 1)
                                ctx.fillText(catS, (bpx - 10 * fitScale) * sx - ctx.measureText(catS).width, (cyCat - 9 * fitScale) * sy)
                                var bbh = Math.min(34 * fitScale, bgh * 0.66 / sers.length)
                                for (var bsi = 0; bsi < sers.length; bsi++) {
                                    var bv = Number((sers[bsi].values || [])[bci] || 0)
                                    var baseBCol = col(pal[bsi % pal.length], 1)
                                    var isHlB = useFocalHl && hlArr.indexOf(bci) >= 0
                                    var bcol = useFocalHl ? (isHlB ? baseBCol : mutedBarCol) : baseBCol
                                    var bLblCol = useFocalHl ? (isHlB ? baseBCol : col(p.chart.text_color, 1)) : baseBCol
                                    var bby = cyCat - bbh * sers.length / 2 + bsi * bbh
                                    var bbw = Math.max(4 * fitScale, bpw * bv / vmax)
                                    ctx.fillStyle = bcol
                                    ctx.fillRect(bpx * sx, bby * sy, bbw * sx, Math.max(2, (bbh - 4 * fitScale) * sy))
                                    ctx.fillStyle = bLblCol
                                    ctx.fillText(fmtN(bv), (bpx + bbw + 8 * fitScale) * sx, (bby + bbh / 2 - 9 * fitScale) * sy)
                                }
                            }
                            if (p.chart.target_value !== null && p.chart.target_value !== undefined) {
                                var btv = Number(p.chart.target_value)
                                if (btv >= 0 && btv <= vmax) {
                                    var btx = bpx + bpw * btv / vmax
                                    ctx.save(); ctx.setLineDash([7 * sx, 5 * sx])
                                    ctx.strokeStyle = col(p.chart.accent_color || "#B5381A", 1); ctx.lineWidth = Math.max(1.5, 2.2 * sx)
                                    ctx.beginPath(); ctx.moveTo(btx * sx, bpy * sy); ctx.lineTo(btx * sx, (bpy + bph) * sy); ctx.stroke()
                                    ctx.restore()
                                }
                            }
                        } else if (ctype === "pie" && cats.length && sers.length) {
                            var ppx = p.x + 24 * fitScale, ppy = p.y + 20 * fitScale
                            var ppw = p.w - 48 * fitScale, pph = p.h - 40 * fitScale
                            var total = 0
                            for (var ti = 0; ti < cats.length; ti++) total += Math.max(0, Number((sers[0].values || [])[ti] || 0))
                            total = total || 1
                            var ang = -Math.PI / 2, psize = Math.min(ppw * 0.56, pph)
                            ctx.font = '700 ' + cfPx + 'px "' + cfFam + '"'
                            for (var pi2 = 0; pi2 < cats.length; pi2++) {
                                var pv = Math.max(0, Number((sers[0].values || [])[pi2] || 0))
                                var sweep = 2 * Math.PI * pv / total
                                ctx.fillStyle = col(pal[pi2 % pal.length], 1)
                                ctx.beginPath(); ctx.moveTo((ppx + psize / 2) * sx, (ppy + pph / 2) * sy)
                                ctx.arc((ppx + psize / 2) * sx, (ppy + pph / 2) * sy, (psize / 2) * sx, ang, ang + Math.max(0.03, sweep - 0.015))
                                ctx.closePath(); ctx.fill(); ang += sweep
                                var ply = ppy + 24 * fitScale + pi2 * 42 * fitScale
                                ctx.fillRect((ppx + psize + 36 * fitScale) * sx, (ply + 4 * fitScale) * sy, 20 * fitScale * sx, 20 * fitScale * sy)
                                ctx.fillStyle = col(p.chart.text_color, 1)
                                ctx.fillText(String(cats[pi2]) + " (" + (100 * pv / total).toFixed(1) + "%)", (ppx + psize + 68 * fitScale) * sx, (ply + 2 * fitScale) * sy)
                            }
                        } else {
                            var px = p.x + 68 * fitScale, py = p.y + 34 * fitScale, pw = p.w - 98 * fitScale, ph = p.h - botPad - 34 * fitScale
                            ctx.font = '400 ' + cfPx + 'px "' + cfFam + '"'
                            for (var g = 0; g < 5; g++) {
                                var gy = py + ph - g * ph / 4
                                ctx.strokeStyle = gridCol; ctx.lineWidth = 1
                                ctx.beginPath(); ctx.moveTo(px * sx, gy * sy); ctx.lineTo((px + pw) * sx, gy * sy); ctx.stroke()
                                ctx.fillStyle = col(p.chart.muted_color, 1)
                                var lab = fmtN(vmax * g / 4)
                                ctx.fillText(lab, (px - 10 * fitScale) * sx - ctx.measureText(lab).width, (gy - 9 * fitScale) * sy)
                            }
                            if (cats.length && sers.length) {
                                var gw = pw / cats.length
                                ctx.font = '700 ' + cfPx + 'px "' + cfFam + '"'
                                for (var si = 0; si < sers.length; si++) {
                                    var baseCol = col(pal[si % pal.length], 1), pts2 = []
                                    for (var ci = 0; ci < cats.length; ci++) {
                                        var v = Number((sers[si].values || [])[ci] || 0)
                                        var isHlC = useFocalHl && hlArr.indexOf(ci) >= 0
                                        var color = useFocalHl ? (isHlC ? baseCol : mutedBarCol) : baseCol
                                        var lblCol = useFocalHl ? (isHlC ? baseCol : col(p.chart.text_color, 1)) : baseCol
                                        var cx2 = px + ci * gw + gw / 2, vy = py + ph - ph * v / vmax
                                        var lxVal = cx2
                                        if (ctype === "line") {
                                            pts2.push([cx2, vy])
                                            ctx.fillStyle = baseCol; ctx.beginPath()
                                            ctx.ellipse((cx2 - 7 * fitScale) * sx, (vy - 7 * fitScale) * sy, 14 * fitScale * sx, 14 * fitScale * sy); ctx.fill()
                                        } else {
                                            var bw = Math.min(64 * fitScale, gw * 0.68 / sers.length)
                                            var bx = cx2 - bw * sers.length / 2 + si * bw
                                            ctx.fillStyle = color
                                            ctx.fillRect(bx * sx, vy * sy, Math.max(2, (bw - 6 * fitScale) * sx), Math.max(1, (py + ph - vy) * sy))
                                            lxVal = bx + (bw - 6 * fitScale) / 2
                                        }
                                        ctx.fillStyle = lblCol
                                        var vlab = fmtN(v)
                                        ctx.fillText(vlab, lxVal * sx - ctx.measureText(vlab).width / 2, (vy - 26 * fitScale) * sy)
                                    }
                                    if (ctype === "line" && pts2.length >= 2) {
                                        ctx.strokeStyle = baseCol; ctx.lineWidth = Math.max(2, 3 * fitScale * sx); pathPts(pts2, false); ctx.stroke()
                                    }
                                }
                                // Đường mục tiêu chuẩn trục 0..vmax khớp 1-1 PPTX (chip nhãn đã có trên header, KHÔNG đè số cột!)
                                if (p.chart.target_value !== null && p.chart.target_value !== undefined) {
                                    var tv = Number(p.chart.target_value)
                                    if (tv >= 0 && tv <= vmax) {
                                        var ty2 = py + ph - ph * tv / vmax
                                        var accCol = col(p.chart.accent_color || "#B5381A", 1)
                                        ctx.save(); ctx.setLineDash([8 * sx, 6 * sx])
                                        ctx.strokeStyle = accCol; ctx.lineWidth = Math.max(1.5, 2.2 * sx)
                                        ctx.beginPath(); ctx.moveTo(px * sx, ty2 * sy); ctx.lineTo((px + pw) * sx, ty2 * sy); ctx.stroke()
                                        ctx.restore()
                                    }
                                }
                                ctx.fillStyle = col(p.chart.muted_color, 1)
                                for (var cj = 0; cj < cats.length; cj++)
                                    ctx.fillText(String(cats[cj]), (px + cj * gw + gw / 2) * sx - ctx.measureText(String(cats[cj])).width / 2, (py + ph + 12 * fitScale) * sy)
                                if (showLeg) {
                                    var lx = px
                                    for (var sj = 0; sj < sers.length; sj++) {
                                        ctx.fillStyle = col(pal[sj % pal.length], 1)
                                        ctx.fillRect(lx * sx, (p.y + p.h - 32 * fitScale) * sy, 22 * fitScale * sx, 14 * fitScale * sy)
                                        ctx.fillStyle = col(p.chart.text_color, 1)
                                        var sn = String(sers[sj].name || "")
                                        ctx.fillText(sn, (lx + 30 * fitScale) * sx, (p.y + p.h - 36 * fitScale) * sy)
                                        lx += Math.max(170 * fitScale, ctx.measureText(sn).width / sx + 64 * fitScale)
                                    }
                                }
                            }
                        }
                    } else if (p.type === "table" && p.headers) {
                        var cols = p.headers.length, rows = p.rows || []
                        var colW = (p.col_widths && p.col_widths.length === cols) ? p.col_widths : null
                        var colA = (p.col_aligns && p.col_aligns.length === cols) ? p.col_aligns : null
                        var rowH = (p.row_heights && p.row_heights.length === rows.length + 1) ? p.row_heights : null
                        var hLines = p._header_lines || null
                        var cLines = p._cell_lines || null
                        var tfPx = Math.round((p.font_size || 12.5) * ptPx * sx * 10) / 10
                        var tfFam = root.canvasFamily(p.font || "Calibri")
                        var tLineH = tfPx * 1.24
                        var hTxtCol = col(p.header_text_color || "#FFFFFF", 1)
                        var hlFillCol = col(p.highlight_fill || "#FDF0EE", 1)
                        var hlTxtCol = col(p.highlight_text_color || p.text_color || "#8F1D1D", 1)
                        ctx.textBaseline = "top"
                        var curX = p.x
                        var rh0 = rowH ? Number(rowH[0]) : (p.h / (rows.length + 1))
                        ctx.font = '700 ' + tfPx + 'px "' + tfFam + '"'
                        for (var hi = 0; hi < cols; hi++) {
                            var cwC = colW ? Number(colW[hi]) : (p.w / cols)
                            ctx.fillStyle = col(p.header_fill, 1)
                            ctx.fillRect(curX * sx, p.y * sy, cwC * sx, rh0 * sy)
                            ctx.fillStyle = hTxtCol
                            var lnsH = (hLines && hLines[hi]) ? hLines[hi] : [String(p.headers[hi] || "")]
                            var hty = p.y * sy + (rh0 * sy - tLineH * lnsH.length) / 2
                            var hal = colA ? colA[hi] : (hi === 0 ? "left" : "center")
                            for (var hli = 0; hli < lnsH.length; hli++) {
                                var htw = ctx.measureText(lnsH[hli]).width
                                var htx = (curX + 10 * fitScale) * sx
                                if (hal === "right") htx = (curX + cwC - 10 * fitScale) * sx - htw
                                else if (hal === "center") htx = curX * sx + (cwC * sx - htw) / 2
                                ctx.fillText(lnsH[hli], htx, hty)
                                hty += tLineH
                            }
                            curX += cwC
                        }
                        var curY = p.y + rh0
                        for (var ri = 0; ri < rows.length; ri++) {
                            var hl = (p.highlight_rows || []).indexOf(ri) >= 0
                            var rhR = rowH ? Number(rowH[ri + 1]) : (p.h / (rows.length + 1))
                            curX = p.x
                            for (var ci2 = 0; ci2 < cols; ci2++) {
                                var cwC2 = colW ? Number(colW[ci2]) : (p.w / cols)
                                ctx.fillStyle = hl ? hlFillCol : col(ri % 2 === 0 ? p.surface : p.surface_alt, 1)
                                ctx.fillRect(curX * sx, curY * sy, cwC2 * sx, rhR * sy)
                                ctx.strokeStyle = col(p.border_color, 0.8); ctx.lineWidth = 1
                                ctx.beginPath()
                                ctx.moveTo(curX * sx, (curY + rhR) * sy)
                                ctx.lineTo((curX + cwC2) * sx, (curY + rhR) * sy)
                                ctx.stroke()
                                ctx.font = ((ci2 === 0 || hl) ? "700 " : "400 ") + tfPx + 'px "' + tfFam + '"'
                                ctx.fillStyle = hl ? hlTxtCol : col(p.text_color, 1)
                                var lnsC = (cLines && cLines[ri] && cLines[ri][ci2]) ? cLines[ri][ci2] : [String((rows[ri] || [])[ci2] || "")]
                                var cty = curY * sy + (rhR * sy - tLineH * lnsC.length) / 2
                                var cal = colA ? colA[ci2] : (ci2 === 0 ? "left" : "center")
                                for (var cli = 0; cli < lnsC.length; cli++) {
                                    var ctw = ctx.measureText(lnsC[cli]).width
                                    var ctxX = (curX + 10 * fitScale) * sx
                                    if (cal === "right") ctxX = (curX + cwC2 - 10 * fitScale) * sx - ctw
                                    else if (cal === "center") ctxX = curX * sx + (cwC2 * sx - ctw) / 2
                                    ctx.fillText(lnsC[cli], ctxX, cty)
                                    cty += tLineH
                                }
                                curX += cwC2
                            }
                            curY += rhR
                        }
                    } else if (p.type === "icon") {
                        var sc = Math.min(p.w, p.h) / 24.0
                        var ox = p.x + (p.w - 24 * sc) / 2, oy = p.y + (p.h - 24 * sc) / 2
                        if (p.name === "clock") { ctx.beginPath(); ctx.ellipse(x, y, w, h); ctx.stroke() }
                        var paths = p.paths || []
                        for (var pi = 0; pi < paths.length; pi++) {
                            ctx.beginPath()
                            for (var qi = 0; qi < paths[pi].length; qi++) {
                                var px = (ox + paths[pi][qi][0] * sc) * sx, py = (oy + paths[pi][qi][1] * sc) * sy
                                if (qi === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py)
                            }
                            ctx.stroke()
                        }
                    } else if (p.type === "ring") {
                        ctx.beginPath(); ctx.ellipse(x, y, w, h)
                        if (p.fill) ctx.fill(); if (p.line) ctx.stroke()
                        var rhr = Number(p.hole_ratio || 0.78)
                        var rix = w * (1 - rhr) / 2, riy = h * (1 - rhr) / 2
                        ctx.fillStyle = scene.background
                        ctx.beginPath(); ctx.ellipse(x + rix, y + riy, w - 2 * rix, h - 2 * riy)
                        ctx.fill(); if (p.line) ctx.stroke()
                    } else if (p.type === "can") {
                        var cap = Math.min(h * 0.24, w * 0.28)
                        if (p.fill) ctx.fillRect(x, y + cap / 2, w, h - cap)
                        ctx.beginPath(); ctx.ellipse(x, y + h - cap, w, cap)
                        if (p.fill) ctx.fill(); if (p.line) ctx.stroke()
                        ctx.beginPath(); ctx.ellipse(x, y, w, cap)
                        if (p.fill) ctx.fill(); if (p.line) ctx.stroke()
                        if (p.line) {
                            ctx.beginPath()
                            ctx.moveTo(x, y + cap / 2); ctx.lineTo(x, y + h - cap / 2)
                            ctx.moveTo(x + w, y + cap / 2); ctx.lineTo(x + w, y + h - cap / 2)
                            ctx.stroke()
                        }
                    } else if (p.type === "cube") {
                        var dp = Math.min(w, h) * 0.20
                        if (p.fill) ctx.fillRect(x, y + dp, w - dp, h - dp)
                        if (p.line) ctx.strokeRect(x, y + dp, w - dp, h - dp)
                        ctx.beginPath()
                        ctx.moveTo(x, y + dp); ctx.lineTo(x + dp, y); ctx.lineTo(x + w, y); ctx.lineTo(x + w - dp, y + dp); ctx.closePath()
                        if (p.fill) ctx.fill(); if (p.line) ctx.stroke()
                        ctx.beginPath()
                        ctx.moveTo(x + w - dp, y + dp); ctx.lineTo(x + w, y); ctx.lineTo(x + w, y + h - dp); ctx.lineTo(x + w - dp, y + h); ctx.closePath()
                        if (p.fill) ctx.fill(); if (p.line) ctx.stroke()
                    } else if (p.type === "cloud") {
                        var puffs = [
                            [x + w * 0.04, y + h * 0.34, w * 0.40, h * 0.60],
                            [x + w * 0.22, y + h * 0.06, w * 0.46, h * 0.74],
                            [x + w * 0.50, y + h * 0.22, w * 0.46, h * 0.70]
                        ]
                        for (var pfi = 0; pfi < puffs.length; pfi++) {
                            ctx.beginPath(); ctx.ellipse(puffs[pfi][0], puffs[pfi][1], puffs[pfi][2], puffs[pfi][3])
                            if (p.fill) ctx.fill(); if (p.line) ctx.stroke()
                        }
                        if (p.fill) ctx.fillRect(x + w * 0.20, y + h * 0.44, w * 0.60, h * 0.48)
                    } else if (p.type === "callout") {
                        var cbh = h * 0.82
                        ctx.beginPath(); ctx.roundedRect(x, y, w, cbh, 10 * sx, 10 * sy)
                        if (p.fill) ctx.fill(); if (p.line) ctx.stroke()
                        ctx.beginPath()
                        ctx.moveTo(x + w * 0.18, y + cbh); ctx.lineTo(x + w * 0.30, y + cbh); ctx.lineTo(x + w * 0.14, y + h); ctx.closePath()
                        if (p.fill) ctx.fill(); if (p.line) ctx.stroke()
                    } else if (["triangle","diamond","hexagon","pentagon","home_plate","chevron","arrow","trapezoid","inv_trapezoid","parallelogram","folded_corner","snip_rect","octagon"].indexOf(p.type) >= 0) {
                        var tip = Math.min(p.w * 0.22, p.h * 0.30)
                        var ins = p.w * Number(p.inset_ratio || 0.14)
                        var sk = Math.min(p.w * 0.18, p.h * 0.40)
                        var chm = Math.min(p.w, p.h) * 0.14
                        var oct = Math.min(p.w, p.h) * 0.26
                        var fcr = Math.min(p.w, p.h) * 0.22
                        var shapes = {
                            triangle: [[p.x+p.w/2,p.y],[p.x+p.w,p.y+p.h],[p.x,p.y+p.h]],
                            diamond: [[p.x+p.w/2,p.y],[p.x+p.w,p.y+p.h/2],[p.x+p.w/2,p.y+p.h],[p.x,p.y+p.h/2]],
                            hexagon: [[p.x+p.w*.25,p.y],[p.x+p.w*.75,p.y],[p.x+p.w,p.y+p.h/2],[p.x+p.w*.75,p.y+p.h],[p.x+p.w*.25,p.y+p.h],[p.x,p.y+p.h/2]],
                            pentagon: [[p.x+p.w/2,p.y],[p.x+p.w,p.y+p.h*.38],[p.x+p.w*.81,p.y+p.h],[p.x+p.w*.19,p.y+p.h],[p.x,p.y+p.h*.38]],
                            home_plate: [[p.x,p.y],[p.x+p.w-tip,p.y],[p.x+p.w,p.y+p.h/2],[p.x+p.w-tip,p.y+p.h],[p.x,p.y+p.h]],
                            chevron: [[p.x,p.y],[p.x+p.w-tip,p.y],[p.x+p.w,p.y+p.h/2],[p.x+p.w-tip,p.y+p.h],[p.x,p.y+p.h],[p.x+tip,p.y+p.h/2]],
                            arrow: [[p.x,p.y+p.h*.3],[p.x+p.w*.62,p.y+p.h*.3],[p.x+p.w*.62,p.y],[p.x+p.w,p.y+p.h/2],[p.x+p.w*.62,p.y+p.h],[p.x+p.w*.62,p.y+p.h*.7],[p.x,p.y+p.h*.7]],
                            trapezoid: [[p.x+ins,p.y],[p.x+p.w-ins,p.y],[p.x+p.w,p.y+p.h],[p.x,p.y+p.h]],
                            inv_trapezoid: [[p.x,p.y],[p.x+p.w,p.y],[p.x+p.w-ins,p.y+p.h],[p.x+ins,p.y+p.h]],
                            parallelogram: [[p.x+sk,p.y],[p.x+p.w,p.y],[p.x+p.w-sk,p.y+p.h],[p.x,p.y+p.h]],
                            folded_corner: [[p.x,p.y],[p.x+p.w,p.y],[p.x+p.w,p.y+p.h-fcr],[p.x+p.w-fcr,p.y+p.h],[p.x,p.y+p.h]],
                            snip_rect: [[p.x+chm,p.y],[p.x+p.w,p.y],[p.x+p.w,p.y+p.h-chm],[p.x+p.w-chm,p.y+p.h],[p.x,p.y+p.h],[p.x,p.y+chm]],
                            octagon: [[p.x+oct,p.y],[p.x+p.w-oct,p.y],[p.x+p.w,p.y+oct],[p.x+p.w,p.y+p.h-oct],[p.x+p.w-oct,p.y+p.h],[p.x+oct,p.y+p.h],[p.x,p.y+p.h-oct],[p.x,p.y+oct]]
                        }
                        pathPts(shapes[p.type], true); if (p.fill) ctx.fill(); if (p.line) ctx.stroke()
                        if (p.type === "folded_corner" && p.line) {
                            pathPts([[p.x+p.w-fcr,p.y+p.h-fcr],[p.x+p.w,p.y+p.h-fcr],[p.x+p.w-fcr,p.y+p.h]], true)
                            ctx.stroke()
                        }
                    }
                    if (p.text) {
                        var fontPx = p.font_size * ptPx * sx
                        ctx.font = (p.italic ? "italic " : "") + (p.bold ? "700 " : "400 ") + Math.round(fontPx * 10) / 10 + 'px "' + root.canvasFamily(p.font) + '"'
                        ctx.fillStyle = col(p.color, 1)
                        ctx.textBaseline = "top"
                        var lines = p._lines || [p.text]
                        var lineH = fontPx * (p.line_spacing || 1.12)
                        var ty = y + 2 * fitScale * sy
                        if (p.valign === "middle") ty = y + (h - lineH * lines.length) / 2
                        else if (p.valign === "bottom") ty = y + h - lineH * lines.length
                        for (var li = 0; li < lines.length; li++) {
                            var tw = ctx.measureText(lines[li]).width
                            var tx = x + 4 * fitScale * sx
                            if (p.align === "center") tx = x + (w - tw) / 2
                            else if (p.align === "right") tx = x + w - tw - 4 * fitScale * sx
                            ctx.fillText(lines[li], tx, ty)
                            ty += lineH
                        }
                    }
                    ctx.restore()
                }
            }
        }
        // Ảnh thực tế trong scene (image primitive) — vẽ đúng khung scene khớp 1-1 PPTX!
        Repeater {
            id: sceneImages
            model: {
                var ps = (slideData && slideData.scene && slideData.scene.primitives) || []
                var out = []
                for (var i = 0; i < ps.length; i++) if (ps[i].type === "image" && ps[i].path) out.push(ps[i])
                return out
            }
            // Chỉ nạp ảnh; Canvas vẽ nó đúng thứ tự primitive để box/nhãn nằm TRÊN ảnh như PPTX.
            delegate: Image {
                visible: false
                property string scenePath: String(modelData.path)
                source: "file:///" + scenePath.replace(/\\/g, "/").replace(/^\//, "")
                onStatusChanged: if (status === Image.Ready) sceneCanvas.loadImage(source)
                Component.onCompleted: if (status === Image.Ready) sceneCanvas.loadImage(source)
            }
        }
        Image {
            id: sceneLogo
            visible: !!(slideData.scene && slideData.scene.logo_path)
            source: visible ? ("file:///" + String(slideData.scene.logo_path).replace(/\\/g, "/").replace(/^\//, "")) : ""
            anchors.left: parent.left; anchors.bottom: parent.bottom
            anchors.leftMargin: parent.width * 0.034; anchors.bottomMargin: parent.height * 0.057
            height: parent.height * 0.056; fillMode: Image.PreserveAspectFit
        }

        // ===== Trình sửa khối trực tiếp trên live view =====
        property bool editMode: false
        property string selectedPrimId: ""
        property var dragState: null
        function prims() { return (slideData.scene && slideData.scene.primitives) || [] }
        function canvasW() { return (slideData.scene.canvas && slideData.scene.canvas.w) || 1600 }
        function canvasH() { return (slideData.scene.canvas && slideData.scene.canvas.h) || 900 }
        function fitScale() { return (slideData.scene.fit && slideData.scene.fit.scale) ? slideData.scene.fit.scale : 1.0 }
        function fitOffsetX() { return (slideData.scene.fit && slideData.scene.fit.offset_x) ? slideData.scene.fit.offset_x : 0 }
        function fitOffsetY() { return (slideData.scene.fit && slideData.scene.fit.offset_y) ? slideData.scene.fit.offset_y : 0 }
        function viewScale() { return Math.min(width / canvasW(), height / canvasH()) }
        function viewOffsetX() { return (width - canvasW() * viewScale()) / 2 }
        function viewOffsetY() { return (height - canvasH() * viewScale()) / 2 }
        function mouseCanvasX(mx) { return (mx - viewOffsetX()) / viewScale() }
        function mouseCanvasY(my) { return (my - viewOffsetY()) / viewScale() }
        function selectedPrim() {
            var ps = prims()
            for (var i = 0; i < ps.length; i++) if (ps[i].id === selectedPrimId) return ps[i]
            return null
        }
        function toDesign(px, py) {
            return { x: (mouseCanvasX(px) - fitOffsetX()) / fitScale(), y: (mouseCanvasY(py) - fitOffsetY()) / fitScale() }
        }
        function patchSelected(patch) {
            if (!selectedPrimId) return
            studio.updateScenePrimitive(slideIndex, selectedPrimId, JSON.stringify(patch))
        }
        MouseArea {
            anchors.fill: parent
            enabled: sceneOverlay.editMode
            z: 60
            onPressed: function(mouse) {
                var ps = sceneOverlay.prims()
                var dx = sceneOverlay.mouseCanvasX(mouse.x)
                var dy = sceneOverlay.mouseCanvasY(mouse.y)
                var sel = sceneOverlay.selectedPrim()
                if (sel && Math.abs(dx - (sel.x + sel.w)) < 26 && Math.abs(dy - (sel.y + sel.h)) < 26) {
                    sceneOverlay.dragState = { mode: "resize", id: sel.id, sx: dx, sy: dy, w: sel.w, h: sel.h }
                    return
                }
                for (var i = ps.length - 1; i >= 0; i--) {
                    var q = ps[i]
                    if (q.w >= sceneOverlay.canvasW() - 4 && q.h >= sceneOverlay.canvasH() - 4) continue
                    if (dx >= q.x && dx <= q.x + q.w && dy >= q.y && dy <= q.y + q.h) {
                        sceneOverlay.selectedPrimId = q.id
                        sceneOverlay.dragState = { mode: "move", id: q.id, sx: dx, sy: dy, x: q.x, y: q.y,
                                                   points: q.points || null }
                        return
                    }
                }
                sceneOverlay.selectedPrimId = ""
                sceneOverlay.dragState = null
            }
            onPositionChanged: function(mouse) {
                var d = sceneOverlay.dragState
                if (!d) return
                var dx = sceneOverlay.mouseCanvasX(mouse.x)
                var dy = sceneOverlay.mouseCanvasY(mouse.y)
                if (d.mode === "move") {
                    selRect.x = sceneOverlay.viewOffsetX() + (d.x + dx - d.sx) * sceneOverlay.viewScale()
                    selRect.y = sceneOverlay.viewOffsetY() + (d.y + dy - d.sy) * sceneOverlay.viewScale()
                } else {
                    selRect.width = Math.max(24, d.w + dx - d.sx) * sceneOverlay.viewScale()
                    selRect.height = Math.max(18, d.h + dy - d.sy) * sceneOverlay.viewScale()
                }
            }
            onReleased: function(mouse) {
                var d = sceneOverlay.dragState
                if (!d) return
                var dx = sceneOverlay.mouseCanvasX(mouse.x)
                var dy = sceneOverlay.mouseCanvasY(mouse.y)
                var k = sceneOverlay.fitScale(), ox = sceneOverlay.fitOffsetX(), oy = sceneOverlay.fitOffsetY()
                if (d.mode === "move") {
                    var patch = { x: Math.round((d.x + dx - d.sx - ox) / k), y: Math.round((d.y + dy - d.sy - oy) / k) }
                    if (d.points) patch.points = d.points.map(function(q) {
                        return [Math.round((q[0] + dx - d.sx - ox) / k), Math.round((q[1] + dy - d.sy - oy) / k)] })
                    sceneOverlay.patchSelected(patch)
                } else {
                    sceneOverlay.patchSelected({ w: Math.round(Math.max(24, d.w + dx - d.sx) / k),
                                                 h: Math.round(Math.max(18, d.h + dy - d.sy) / k) })
                }
                sceneOverlay.dragState = null
            }
            onDoubleClicked: function(mouse) {
                var sel = sceneOverlay.selectedPrim()
                if (sel && sel.text !== undefined) {
                    textEditor.text = sel.text || ""
                    textEditor.visible = true
                    textEditor.forceActiveFocus()
                }
            }
        }
        Rectangle {
            id: selRect
            visible: sceneOverlay.editMode && !!sceneOverlay.selectedPrim()
            z: 61
            color: "transparent"; border.color: "#2563EB"; border.width: 2
            property var sp: sceneOverlay.selectedPrim()
            x: sp ? sceneOverlay.viewOffsetX() + sp.x * sceneOverlay.viewScale() : 0
            y: sp ? sceneOverlay.viewOffsetY() + sp.y * sceneOverlay.viewScale() : 0
            width: sp ? sp.w * sceneOverlay.viewScale() : 0
            height: sp ? sp.h * sceneOverlay.viewScale() : 0
            Rectangle {
                width: 14; height: 14; radius: 3; color: "#2563EB"
                anchors.right: parent.right; anchors.bottom: parent.bottom
                anchors.rightMargin: -7; anchors.bottomMargin: -7
            }
        }
        Rectangle {
            id: editToggle
            z: 70
            anchors.left: parent.left; anchors.bottom: parent.bottom
            anchors.leftMargin: 10; anchors.bottomMargin: 8
            width: editToggleLabel.implicitWidth + 18; height: 24; radius: 12
            opacity: sceneOverlay.editMode ? 1.0 : 0.72
            color: sceneOverlay.editMode ? "#2563EB" : Qt.rgba(0, 0, 0, 0.55)
            Text { id: editToggleLabel; anchors.centerIn: parent; color: "#FFFFFF"
                   font.pixelSize: 11; font.weight: Font.Bold
                   text: sceneOverlay.editMode ? "Đang sửa khối — bấm để xong" : "✎ Sửa khối" }
            MouseArea { anchors.fill: parent; onClicked: sceneOverlay.editMode = !sceneOverlay.editMode }
        }
        Rectangle {
            id: layerPanel
            visible: sceneOverlay.editMode
            z: 70
            anchors.right: parent.right; anchors.top: parent.top; anchors.bottom: parent.bottom
            width: 262
            color: Qt.rgba(0.07, 0.09, 0.13, 0.94)
            Column {
                anchors.fill: parent; anchors.margins: 10; spacing: 6
                Text { text: "LỚP / KHỐI"; color: "#FFFFFF"; font.pixelSize: 12; font.weight: Font.Bold }
                Row {
                    spacing: 4
                    Repeater {
                        model: [["text","Chữ"],["rect","Hình"],["ellipse","Tròn"],["icon","Biểu tượng"],["line","Đường"]]
                        Rectangle {
                            width: 40; height: 26; radius: 6; color: "#1F2937"
                            Text { anchors.centerIn: parent; text: modelData[1]; color: "#FFFFFF"; font.pixelSize: 10 }
                            MouseArea { anchors.fill: parent; onClicked: {
                                var id = studio.addScenePrimitive(slideIndex, modelData[0])
                                if (id) sceneOverlay.selectedPrimId = id
                            } }
                        }
                    }
                }
                Row {
                    spacing: 4
                    Repeater {
                        model: [["Nhân bản","dup"],["Xóa","del"],["Lên lớp","up"],["Xuống","down"],["Hoàn tác","undo"]]
                        Rectangle {
                            width: 40; height: 26; radius: 6; color: "#374151"
                            Text { anchors.centerIn: parent; text: modelData[0]; color: "#FFFFFF"; font.pixelSize: 9 }
                            MouseArea { anchors.fill: parent; onClicked: {
                                var sel = sceneOverlay.selectedPrim()
                                if (modelData[1] === "undo") { studio.undo(); return }
                                if (!sel) return
                                if (modelData[1] === "del") { sceneOverlay.patchSelected({deleted: true}); sceneOverlay.selectedPrimId = "" }
                                else if (modelData[1] === "dup") {
                                    var nid = studio.duplicateScenePrimitive(slideIndex, sel.id, JSON.stringify(sel))
                                    if (nid) sceneOverlay.selectedPrimId = nid
                                }
                                else if (modelData[1] === "up") sceneOverlay.patchSelected({z: (sel.z || 0) + 2})
                                else if (modelData[1] === "down") sceneOverlay.patchSelected({z: (sel.z || 0) - 2})
                            } }
                        }
                    }
                }
                Row {
                    spacing: 4
                    Text { text: "Màu:"; color: "#D1D5DB"; font.pixelSize: 11 }
                    Repeater {
                        model: ["#B5381A","#1E4D5C","#2E6B4E","#8A6216","#2563EB","#111111","#FFFFFF"]
                        Rectangle {
                            width: 20; height: 20; radius: 10; color: modelData
                            border.color: "#9CA3AF"; border.width: 1
                            MouseArea { anchors.fill: parent; onClicked: {
                                var sel = sceneOverlay.selectedPrim(); if (!sel) return
                                if (sel.type === "text" || sel.type === "icon")
                                    sceneOverlay.patchSelected(sel.type === "icon" ? {line: modelData} : {color: modelData})
                                else sceneOverlay.patchSelected({fill: modelData})
                            } }
                        }
                    }
                }
                Row {
                    spacing: 4
                    Text { text: "Cỡ chữ:"; color: "#D1D5DB"; font.pixelSize: 11 }
                    Repeater {
                        model: [["A−",-2],["A+",2],["Đậm",0]]
                        Rectangle {
                            width: 38; height: 24; radius: 6; color: "#1F2937"
                            Text { anchors.centerIn: parent; text: modelData[0]; color: "#FFFFFF"; font.pixelSize: 11 }
                            MouseArea { anchors.fill: parent; onClicked: {
                                var sel = sceneOverlay.selectedPrim(); if (!sel) return
                                if (modelData[1] === 0) sceneOverlay.patchSelected({bold: !sel.bold})
                                else sceneOverlay.patchSelected({font_size: Math.max(8, (sel.font_size || 16) + modelData[1])})
                            } }
                        }
                    }
                }
                Text { text: "Bấm khối để chọn · kéo để di chuyển · kéo góc để đổi cỡ · bấm đúp sửa chữ"
                       color: "#9CA3AF"; font.pixelSize: 10; wrapMode: Text.WordWrap; width: 242 }
                ListView {
                    width: 242; height: layerPanel.height - 210; clip: true
                    model: sceneOverlay.prims().slice().reverse()
                    delegate: Rectangle {
                        width: 242; height: 26; radius: 5
                        color: modelData.id === sceneOverlay.selectedPrimId ? "#2563EB" : "transparent"
                        Text {
                            anchors.left: parent.left; anchors.leftMargin: 8
                            anchors.verticalCenter: parent.verticalCenter
                            width: 226; elide: Text.ElideRight
                            color: "#FFFFFF"; font.pixelSize: 11
                            text: modelData.type + " · " + (modelData.text ? modelData.text : modelData.id)
                        }
                        MouseArea { anchors.fill: parent; onClicked: sceneOverlay.selectedPrimId = modelData.id }
                    }
                }
            }
        }
        Rectangle {
            id: textEditorBox
            visible: textEditor.visible
            z: 80
            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
            anchors.margins: 14; height: 92; radius: 12; color: "#111827"
            TextEdit {
                id: textEditor
                visible: false
                anchors.fill: parent; anchors.margins: 10
                color: "#FFFFFF"; font.pixelSize: 15; wrapMode: TextEdit.Wrap
                Keys.onEscapePressed: visible = false
                Keys.onReturnPressed: function(event) {
                    if (event.modifiers & Qt.ControlModifier) {
                        sceneOverlay.patchSelected({text: textEditor.text})
                        textEditor.visible = false
                    } else event.accepted = false
                }
            }
            Text { anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 6
                   text: "Ctrl+Enter lưu · Esc hủy"; color: "#9CA3AF"; font.pixelSize: 10 }
        }
        Rectangle {
            visible: !!(slideData.scene && slideData.scene.animation && slideData.scene.animation.enabled)
            anchors.right: parent.right; anchors.bottom: parent.bottom
            anchors.rightMargin: 10; anchors.bottomMargin: 10
            width: animLabel.implicitWidth + 20; height: 26; radius: 13
            color: Qt.rgba(0, 0, 0, 0.55)
            Text {
                id: animLabel
                anchors.centerIn: parent
                color: "#FFFFFF"; font.pixelSize: 11; font.weight: Font.Bold
                text: visible && slideData.scene.animation
                      ? ("Hiệu ứng: " + slideData.scene.animation.transition + " · " + slideData.scene.animation.entrance)
                      : ""
            }
        }
    }
}
