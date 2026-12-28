import QtQuick
import QtQuick.Layouts

// Xem trước trực quan 1 slide theo đúng theme token & tỷ lệ khung hình (hỗ trợ đủ 13 layout)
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
        if (r === "green" || r === "đạt") return "#2EA043"
        if (r === "red" || r === "nguy cơ") return "#F85149"
        return "#D29922"
    }

    function ragLabel(rag) {
        var r = String(rag || "amber").toLowerCase()
        if (r === "green" || r === "đạt") return "ĐẠT"
        if (r === "red" || r === "nguy cơ") return "NGUY CƠ"
        return "CẢNH BÁO"
    }

    property real targetRatio: aspectRatio()
    property real canvasW: Math.min(width - 16, (height - 16) * targetRatio)
    property real canvasH: canvasW / targetRatio

    Rectangle {
        id: slideFrame
        width: Math.max(280, root.canvasW)
        height: Math.max(180, root.canvasH)
        anchors.centerIn: parent
        color: slideTheme.bg_color || "#1B2027"
        border.width: root.isProcessing ? 2 : 1
        border.color: root.isProcessing ? (slideTheme.accent_color || "#E86A17") : (slideTheme.border_color || "#3B4654")
        radius: 3
        clip: true

        Behavior on border.color { ColorAnimation { duration: 150 } }

        // Dải nhấn công nghiệp trên cùng
        Rectangle {
            id: topAccentBar
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            height: 4
            color: slideTheme.accent_color || "#E86A17"
        }

        // Bố cục COVER riêng biệt
        Item {
            visible: String(slideData.layout || "").toLowerCase() === "cover"
            anchors.fill: parent

            Rectangle {
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                anchors.left: parent.left
                width: 10
                color: slideTheme.accent_color || "#E86A17"
            }

            Rectangle {
                anchors.fill: parent
                anchors.leftMargin: 34
                anchors.rightMargin: 24
                anchors.topMargin: 30
                anchors.bottomMargin: 34
                color: slideTheme.surface_color || "#232A33"
                border.width: 1
                border.color: slideTheme.border_color || "#3B4654"

                Rectangle {
                    anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                    height: 3; color: slideTheme.accent_color || "#E86A17"
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 10

                    Text {
                        text: "INDUSTRIAL REPORT STUDIO  //  BÁO CÁO KỸ THUẬT & VẬN HÀNH"
                        color: slideTheme.accent_color || "#E86A17"
                        font.family: "Consolas, DejaVu Sans Mono, monospace"
                        font.pixelSize: 10
                        font.weight: Font.Bold
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }

                    Text {
                        text: slideData.title || "Tiêu đề báo cáo công nghiệp"
                        color: slideTheme.text_color || "#E6EDF3"
                        font.pixelSize: Math.round(Math.max(17, Math.min(26, slideFrame.width * 0.032)))
                        font.weight: Font.Bold
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }

                    Text {
                        visible: text.length > 0
                        text: slideData.conclusion || ""
                        color: slideTheme.muted_color || "#9BA7B4"
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        Repeater {
                            model: slideData.bullets || []
                            Text {
                                Layout.fillWidth: true
                                text: "▪  " + modelData
                                color: slideTheme.text_color || "#E6EDF3"
                                font.pixelSize: 11
                                wrapMode: Text.WordWrap
                            }
                        }
                    }

                    Item { Layout.fillHeight: true }
                }
            }
        }

        // Bố cục các slide nội dung (12 layout còn lại)
        ColumnLayout {
            visible: String(slideData.layout || "").toLowerCase() !== "cover"
            anchors.fill: parent
            anchors.topMargin: 12
            anchors.bottomMargin: 10
            anchors.leftMargin: 18
            anchors.rightMargin: 18
            spacing: 8

            // Header slide
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Text {
                    Layout.fillWidth: true
                    text: slideData.title || ("Slide " + (slideIndex + 1))
                    color: slideTheme.text_color || "#E6EDF3"
                    font.pixelSize: Math.round(Math.max(13, Math.min(18, slideFrame.width * 0.023)))
                    font.weight: Font.Bold
                    elide: Text.ElideRight
                }
                Rectangle {
                    color: slideTheme.surface_alt_color || "#2B3440"
                    border.width: 1
                    border.color: slideTheme.border_color || "#3B4654"
                    radius: 3
                    implicitWidth: tagText.implicitWidth + 10
                    implicitHeight: 19
                    Text {
                        id: tagText
                        anchors.centerIn: parent
                        text: String(slideData.layout || "AGENDA").toUpperCase()
                        color: slideTheme.muted_color || "#9BA7B4"
                        font.family: "Consolas, DejaVu Sans Mono, monospace"
                        font.pixelSize: 9
                        font.weight: Font.Bold
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                height: 1
                color: slideTheme.border_color || "#3B4654"
            }

            // Hộp kết luận điều hành
            Rectangle {
                visible: String(slideData.conclusion || "").length > 0
                Layout.fillWidth: true
                implicitHeight: concText.implicitHeight + 12
                color: slideTheme.surface_color || "#232A33"
                border.width: 1
                border.color: slideTheme.border_color || "#3B4654"

                Rectangle {
                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
                    width: 3; color: slideTheme.accent_color || "#E86A17"
                }
                Text {
                    id: concText
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 8
                    anchors.topMargin: 5
                    anchors.bottomMargin: 5
                    text: slideData.conclusion || ""
                    color: slideTheme.text_color || "#E6EDF3"
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
            }

            // Vùng nội dung chính theo từng layout
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true

                // 1. KPI layout
                ColumnLayout {
                    visible: String(slideData.layout || "") === "kpi"
                    anchors.fill: parent
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 8
                        Repeater {
                            model: (slideData.kpis || []).slice(0, 4)
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                color: slideTheme.surface_color || "#232A33"
                                border.width: 1
                                border.color: slideTheme.border_color || "#3B4654"
                                radius: 3

                                Rectangle {
                                    anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                                    height: 3; color: root.ragColor(modelData.rag)
                                }

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 7
                                    spacing: 2
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.label || "KPI"
                                        color: slideTheme.muted_color || "#9BA7B4"
                                        font.pixelSize: 10
                                        font.weight: Font.DemiBold
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: (modelData.value || "—") + " " + (modelData.unit || "")
                                        color: slideTheme.text_color || "#E6EDF3"
                                        font.family: "Consolas, DejaVu Sans Mono, monospace"
                                        font.pixelSize: Math.round(Math.max(13, Math.min(22, slideFrame.width * 0.026)))
                                        font.weight: Font.Bold
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.delta || ""
                                        color: slideTheme.muted_color || "#9BA7B4"
                                        font.family: "Consolas, DejaVu Sans Mono, monospace"
                                        font.pixelSize: 9
                                        elide: Text.ElideRight
                                    }
                                    Item { Layout.fillHeight: true }
                                    Rectangle {
                                        color: root.ragColor(modelData.rag)
                                        radius: 2
                                        implicitWidth: rLbl.implicitWidth + 10
                                        implicitHeight: 15
                                        Text {
                                            id: rLbl
                                            anchors.centerIn: parent
                                            text: root.ragLabel(modelData.rag)
                                            color: "#FFFFFF"
                                            font.family: "Consolas, DejaVu Sans Mono, monospace"
                                            font.pixelSize: 9
                                            font.weight: Font.Bold
                                        }
                                    }
                                }
                            }
                        }
                    }

                    Rectangle {
                        visible: (slideData.bullets || []).length > 0
                        Layout.fillWidth: true
                        implicitHeight: 34
                        color: slideTheme.surface_alt_color || "#2B3440"
                        border.width: 1
                        border.color: slideTheme.border_color || "#3B4654"
                        Text {
                            anchors.fill: parent
                            anchors.margins: 7
                            text: "▪  " + ((slideData.bullets || [])[0] || "")
                            color: slideTheme.text_color || "#E6EDF3"
                            font.pixelSize: 10
                            elide: Text.ElideRight
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                }

                // 2. CHART layout (Vẽ biểu đồ cột / đường / tròn thật bằng QML Canvas!)
                RowLayout {
                    visible: String(slideData.layout || "") === "chart"
                    anchors.fill: parent
                    spacing: 8

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: 7
                        color: slideTheme.surface_color || "#232A33"
                        border.width: 1
                        border.color: slideTheme.border_color || "#3B4654"

                        Canvas {
                            id: chartCanvas
                            anchors.fill: parent
                            anchors.margins: 10
                            property var chartObj: slideData.chart || null
                            property string accentHex: slideTheme.accent_color || "#E86A17"
                            property string textHex: slideTheme.text_color || "#E6EDF3"
                            property string mutedHex: slideTheme.muted_color || "#9BA7B4"
                            property string gridHex: slideTheme.border_color || "#3B4654"

                            onChartObjChanged: requestPaint()
                            onAccentHexChanged: requestPaint()
                            onWidthChanged: requestPaint()
                            onHeightChanged: requestPaint()

                            onPaint: {
                                var ctx = getContext("2d")
                                ctx.reset()
                                var ch = chartObj
                                if (!ch || !ch.categories || !ch.series || ch.series.length === 0) {
                                    ctx.fillStyle = mutedHex
                                    ctx.font = "11px sans-serif"
                                    ctx.fillText("Chưa có dữ liệu biểu đồ", 12, 24)
                                    return
                                }
                                var w = width
                                var h = height
                                var ctype = String(ch.type || "column").toLowerCase()
                                var cats = ch.categories
                                var series = ch.series
                                var palette = [accentHex, "#6B7C8F", "#9BA7B4", "#B85C20", "#4B5968"]

                                // Tiêu đề biểu đồ
                                var topPad = 20
                                if (ch.title) {
                                    ctx.fillStyle = textHex
                                    ctx.font = "bold 11px sans-serif"
                                    ctx.fillText(String(ch.title).slice(0, 52), 4, 12)
                                }

                                if (ctype === "pie") {
                                    var vals = series[0].values || []
                                    var sum = 0
                                    for (var i = 0; i < vals.length; i++) sum += Math.max(0, Number(vals[i]) || 0)
                                    if (sum <= 0) sum = 1
                                    var cx = w * 0.36
                                    var cy = topPad + (h - topPad) * 0.5
                                    var rad = Math.max(20, Math.min(w * 0.28, (h - topPad) * 0.42))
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

                                        // Chú giải bên phải
                                        var ly = topPad + 16 + p * 18
                                        ctx.fillStyle = palette[p % palette.length]
                                        ctx.fillRect(w * 0.66, ly - 8, 9, 9)
                                        ctx.fillStyle = textHex
                                        ctx.font = "10px sans-serif"
                                        ctx.fillText(String(cats[p]).slice(0, 18) + " (" + v + ")", w * 0.66 + 14, ly)
                                    }
                                    return
                                }

                                var padL = 34, padR = 10, padB = 26
                                var plotW = Math.max(40, w - padL - padR)
                                var plotH = Math.max(40, h - topPad - padB)
                                var maxV = 1
                                for (var s = 0; s < series.length; s++) {
                                    var sv = series[s].values || []
                                    for (var k = 0; k < sv.length; k++) {
                                        if (Number(sv[k]) > maxV) maxV = Number(sv[k])
                                    }
                                }
                                maxV = maxV * 1.12

                                // Lưới ngang
                                ctx.strokeStyle = gridHex
                                ctx.lineWidth = 1
                                ctx.fillStyle = mutedHex
                                ctx.font = "9px monospace"
                                for (var g = 0; g <= 4; g++) {
                                    var gy = topPad + plotH - (plotH * g / 4)
                                    ctx.beginPath()
                                    ctx.moveTo(padL, gy)
                                    ctx.lineTo(padL + plotW, gy)
                                    ctx.stroke()
                                    ctx.fillText(Math.round(maxV * g / 4).toString(), 2, gy + 3)
                                }

                                var stepW = plotW / Math.max(1, cats.length)
                                if (ctype === "line") {
                                    for (var ls = 0; ls < series.length; ls++) {
                                        var lvals = series[ls].values || []
                                        ctx.strokeStyle = palette[ls % palette.length]
                                        ctx.fillStyle = palette[ls % palette.length]
                                        ctx.lineWidth = 2
                                        ctx.beginPath()
                                        for (var li = 0; li < cats.length; li++) {
                                            var lx = padL + stepW * li + stepW * 0.5
                                            var ly2 = topPad + plotH - ((Number(lvals[li]) || 0) / maxV) * plotH
                                            if (li === 0) ctx.moveTo(lx, ly2); else ctx.lineTo(lx, ly2)
                                        }
                                        ctx.stroke()
                                        for (var lj = 0; lj < cats.length; lj++) {
                                            var dx = padL + stepW * lj + stepW * 0.5
                                            var dy = topPad + plotH - ((Number(lvals[lj]) || 0) / maxV) * plotH
                                            ctx.beginPath()
                                            ctx.arc(dx, dy, 3, 0, Math.PI * 2)
                                            ctx.fill()
                                        }
                                    }
                                } else {
                                    var groupW = stepW * 0.72
                                    var barW = Math.max(6, groupW / Math.max(1, series.length) - 2)
                                    for (var ci = 0; ci < cats.length; ci++) {
                                        var gx = padL + stepW * ci + (stepW - groupW) / 2
                                        for (var bs = 0; bs < series.length; bs++) {
                                            var bv = Number((series[bs].values || [])[ci]) || 0
                                            var bh = (bv / maxV) * plotH
                                            ctx.fillStyle = palette[bs % palette.length]
                                            ctx.fillRect(gx + bs * (barW + 2), topPad + plotH - bh, barW, bh)
                                        }
                                    }
                                }

                                // Nhãn trục X
                                ctx.fillStyle = textHex
                                ctx.font = "9.5px sans-serif"
                                for (var xi = 0; xi < cats.length; xi++) {
                                    var tx = padL + stepW * xi + 4
                                    ctx.fillText(String(cats[xi]).slice(0, 12), tx, h - 8)
                                }
                            }
                        }
                    }

                    Rectangle {
                        visible: (slideData.bullets || []).length > 0
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: 3
                        color: slideTheme.surface_color || "#232A33"
                        border.width: 1
                        border.color: slideTheme.border_color || "#3B4654"
                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 8
                            spacing: 5
                            Text {
                                text: "Nhận định chính"
                                color: slideTheme.accent_color || "#E86A17"
                                font.pixelSize: 10
                                font.weight: Font.Bold
                            }
                            Repeater {
                                model: (slideData.bullets || []).slice(0, 4)
                                Text {
                                    Layout.fillWidth: true
                                    text: "▪ " + modelData
                                    color: slideTheme.text_color || "#E6EDF3"
                                    font.pixelSize: 10
                                    wrapMode: Text.WordWrap
                                }
                            }
                            Item { Layout.fillHeight: true }
                        }
                    }
                }

                // 3. TABLE & RISK-ACTION layout
                ColumnLayout {
                    visible: String(slideData.layout || "") === "table" || String(slideData.layout || "") === "risk-action"
                    anchors.fill: parent
                    spacing: 2

                    property var tblHeaders: {
                        if (String(slideData.layout || "") === "risk-action" && (slideData.risks || []).length > 0)
                            return ["Rủi ro", "Tác động", "Mức", "Hành động", "Owner", "Hạn"]
                        return (slideData.table && slideData.table.headers) ? slideData.table.headers : []
                    }
                    property var tblRows: {
                        if (String(slideData.layout || "") === "risk-action" && (slideData.risks || []).length > 0) {
                            return slideData.risks.slice(0, 6).map(function(r) {
                                return [r.risk || "", r.impact || "", root.ragLabel(r.rag), r.action || "", r.owner || "", r.deadline || ""]
                            })
                        }
                        return (slideData.table && slideData.table.rows) ? slideData.table.rows.slice(0, 7) : []
                    }

                    // Header row
                    Rectangle {
                        Layout.fillWidth: true
                        height: 24
                        color: slideTheme.surface_alt_color || "#2B3440"
                        border.width: 1
                        border.color: slideTheme.border_color || "#3B4654"
                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 6; anchors.rightMargin: 6
                            spacing: 4
                            Repeater {
                                model: parent.parent.parent.tblHeaders
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData
                                    color: index === 0 ? (slideTheme.accent_color || "#E86A17") : (slideTheme.text_color || "#E6EDF3")
                                    font.pixelSize: 10
                                    font.weight: Font.Bold
                                    elide: Text.ElideRight
                                }
                            }
                        }
                    }

                    // Data rows
                    Repeater {
                        model: parent.tblRows
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.maximumHeight: 28
                            color: index % 2 === 0 ? (slideTheme.surface_color || "#232A33") : (slideTheme.surface_alt_color || "#2B3440")
                            border.width: 1
                            border.color: slideTheme.border_color || "#3B4654"
                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 6; anchors.rightMargin: 6
                                spacing: 4
                                Repeater {
                                    model: modelData
                                    Text {
                                        Layout.fillWidth: true
                                        text: String(modelData)
                                        color: {
                                            var u = String(modelData).toUpperCase()
                                            if (u === "NGUY CƠ" || u === "RED") return "#F85149"
                                            if (u === "CẢNH BÁO" || u === "AMBER") return "#D29922"
                                            if (u === "ĐẠT" || u === "GREEN") return "#2EA043"
                                            return slideTheme.text_color || "#E6EDF3"
                                        }
                                        font.pixelSize: 9
                                        font.weight: (String(modelData).toUpperCase() === "NGUY CƠ" || String(modelData).toUpperCase() === "ĐẠT") ? Font.Bold : Font.Normal
                                        elide: Text.ElideRight
                                    }
                                }
                            }
                        }
                    }
                    Item { Layout.fillHeight: true }
                }

                // 4. PROCESS layout
                RowLayout {
                    visible: String(slideData.layout || "") === "process"
                    anchors.fill: parent
                    spacing: 6
                    Repeater {
                        model: (slideData.steps || []).slice(0, 5)
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            color: slideTheme.surface_color || "#232A33"
                            border.width: 1
                            border.color: slideTheme.border_color || "#3B4654"
                            radius: 3

                            Rectangle {
                                anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
                                height: 22; color: slideTheme.surface_alt_color || "#2B3440"
                                Rectangle {
                                    anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
                                    width: 4; color: root.ragColor(modelData.rag)
                                }
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.left: parent.left; anchors.leftMargin: 9
                                    text: "BƯỚC " + (modelData.step || (index + 1))
                                    color: slideTheme.accent_color || "#E86A17"
                                    font.family: "Consolas, DejaVu Sans Mono, monospace"
                                    font.pixelSize: 9
                                    font.weight: Font.Bold
                                }
                            }
                            ColumnLayout {
                                anchors.fill: parent
                                anchors.topMargin: 28; anchors.margins: 8
                                spacing: 4
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.title || ""
                                    color: slideTheme.text_color || "#E6EDF3"
                                    font.pixelSize: 11
                                    font.weight: Font.Bold
                                    wrapMode: Text.WordWrap
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.detail || ""
                                    color: slideTheme.muted_color || "#9BA7B4"
                                    font.pixelSize: 10
                                    wrapMode: Text.WordWrap
                                }
                                Item { Layout.fillHeight: true }
                            }
                        }
                    }
                }

                // 5. TIMELINE layout
                ColumnLayout {
                    visible: String(slideData.layout || "") === "timeline"
                    anchors.fill: parent
                    spacing: 8
                    Item {
                        Layout.fillWidth: true
                        height: 28
                        Rectangle {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left; anchors.right: parent.right
                            height: 3; color: slideTheme.border_color || "#3B4654"
                        }
                        RowLayout {
                            anchors.fill: parent
                            Repeater {
                                model: (slideData.milestones || slideData.steps || []).slice(0, 5)
                                Item {
                                    Layout.fillWidth: true; Layout.fillHeight: true
                                    Rectangle {
                                        anchors.centerIn: parent
                                        width: 12; height: 12; radius: 6
                                        color: root.ragColor(modelData.rag)
                                    }
                                }
                            }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 6
                        Repeater {
                            model: (slideData.milestones || slideData.steps || []).slice(0, 5)
                            Rectangle {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                color: slideTheme.surface_color || "#232A33"
                                border.width: 1; border.color: slideTheme.border_color || "#3B4654"
                                ColumnLayout {
                                    anchors.fill: parent; anchors.margins: 8; spacing: 4
                                    Text {
                                        text: modelData.date || modelData.step || ""
                                        color: slideTheme.accent_color || "#E86A17"
                                        font.family: "Consolas, DejaVu Sans Mono, monospace"
                                        font.pixelSize: 10; font.weight: Font.Bold
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.title || ""
                                        color: slideTheme.text_color || "#E6EDF3"
                                        font.pixelSize: 10; font.weight: Font.Bold; wrapMode: Text.WordWrap
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.detail || ""
                                        color: slideTheme.muted_color || "#9BA7B4"
                                        font.pixelSize: 9; wrapMode: Text.WordWrap
                                    }
                                    Item { Layout.fillHeight: true }
                                }
                            }
                        }
                    }
                }

                // 6. TWO-COL & COMPARISON layout
                RowLayout {
                    visible: String(slideData.layout || "") === "two-col" || String(slideData.layout || "") === "comparison"
                    anchors.fill: parent
                    spacing: 8
                    Repeater {
                        model: [
                            { title: slideData.left_title || "Hiện trạng / Phương án A", items: slideData.left_bullets || (slideData.bullets || []).slice(0, 3), accent: false },
                            { title: slideData.right_title || "Giải pháp / Phương án B", items: slideData.right_bullets || (slideData.bullets || []).slice(3, 6), accent: true }
                        ]
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            color: slideTheme.surface_color || "#232A33"
                            border.width: 1; border.color: slideTheme.border_color || "#3B4654"
                            ColumnLayout {
                                anchors.fill: parent; spacing: 0
                                Rectangle {
                                    Layout.fillWidth: true; height: 26
                                    color: slideTheme.surface_alt_color || "#2B3440"
                                    Text {
                                        anchors.fill: parent; anchors.leftMargin: 8; anchors.rightMargin: 8
                                        verticalAlignment: Text.AlignVCenter
                                        text: modelData.title
                                        color: modelData.accent ? (slideTheme.accent_color || "#E86A17") : (slideTheme.text_color || "#E6EDF3")
                                        font.pixelSize: 10; font.weight: Font.Bold; elide: Text.ElideRight
                                    }
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.margins: 8; spacing: 4
                                    Repeater {
                                        model: modelData.items
                                        Text {
                                            Layout.fillWidth: true
                                            text: "▪  " + modelData
                                            color: slideTheme.text_color || "#E6EDF3"
                                            font.pixelSize: 10; wrapMode: Text.WordWrap
                                        }
                                    }
                                    Item { Layout.fillHeight: true }
                                }
                            }
                        }
                    }
                }

                // 7. IMAGE-CAPTION layout
                RowLayout {
                    visible: String(slideData.layout || "") === "image-caption"
                    anchors.fill: parent
                    spacing: 8
                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 6
                        color: slideTheme.surface_alt_color || "#2B3440"
                        border.width: 1; border.color: slideTheme.border_color || "#3B4654"
                        Text {
                            anchors.centerIn: parent; width: parent.width - 20
                            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                            text: slideData.image_caption || "[KHUNG ẢNH / SƠ ĐỒ KỸ THUẬT]"
                            color: slideTheme.muted_color || "#9BA7B4"
                            font.family: "Consolas, DejaVu Sans Mono, monospace"
                            font.pixelSize: 10
                        }
                    }
                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 4
                        color: slideTheme.surface_color || "#232A33"
                        border.width: 1; border.color: slideTheme.border_color || "#3B4654"
                        ColumnLayout {
                            anchors.fill: parent; anchors.margins: 8; spacing: 5
                            Text {
                                text: slideData.caption_title || "Chú thích & Thông số"
                                color: slideTheme.accent_color || "#E86A17"
                                font.pixelSize: 10; font.weight: Font.Bold
                            }
                            Repeater {
                                model: slideData.bullets || []
                                Text {
                                    Layout.fillWidth: true; text: "▪ " + modelData
                                    color: slideTheme.text_color || "#E6EDF3"; font.pixelSize: 10; wrapMode: Text.WordWrap
                                }
                            }
                            Item { Layout.fillHeight: true }
                        }
                    }
                }

                // 7b. CODE layout (SPEC 17: khối mã nguồn mono giữ thụt lề + giải thích tham số/luồng)
                RowLayout {
                    visible: String(slideData.layout || "") === "code"
                    anchors.fill: parent
                    spacing: 8
                    Rectangle {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 7
                        color: "#0F141A"
                        border.width: 1; border.color: slideTheme.border_color || "#3B4654"
                        radius: 4
                        ColumnLayout {
                            anchors.fill: parent; spacing: 0
                            Rectangle {
                                Layout.fillWidth: true; height: 24
                                color: "#1A222D"
                                Text {
                                    anchors.fill: parent; anchors.leftMargin: 8; anchors.rightMargin: 8
                                    verticalAlignment: Text.AlignVCenter
                                    text: ((slideData.code_block && slideData.code_block.filename) ? (slideData.code_block.filename + "  //  ") : "")
                                          + String((slideData.code_block && slideData.code_block.language) || "CODE").toUpperCase()
                                    color: slideTheme.accent_color || "#F59E0B"
                                    font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold
                                }
                            }
                            Text {
                                Layout.fillWidth: true; Layout.fillHeight: true; Layout.margins: 8
                                text: (slideData.code_block && slideData.code_block.code) || slideData.code || "# Chưa có đoạn mã nguồn"
                                color: "#E6EDF3"
                                font.family: studio.monoFont; font.pixelSize: 9
                                wrapMode: Text.NoWrap; elide: Text.ElideRight
                            }
                        }
                    }
                    Rectangle {
                        visible: (slideData.bullets || []).length > 0
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 4
                        color: slideTheme.surface_color || "#232A33"
                        border.width: 1; border.color: slideTheme.border_color || "#3B4654"
                        radius: 4
                        ColumnLayout {
                            anchors.fill: parent; anchors.margins: 8; spacing: 5
                            Text {
                                text: slideData.right_title || "Giải thích & Tham số"
                                color: slideTheme.accent_color || "#F59E0B"
                                font.pixelSize: 10; font.weight: Font.Bold
                            }
                            Repeater {
                                model: (slideData.bullets || []).slice(0, 5)
                                Text {
                                    Layout.fillWidth: true; text: "▪ " + modelData
                                    color: slideTheme.text_color || "#E6EDF3"; font.pixelSize: 10; wrapMode: Text.WordWrap
                                }
                            }
                            Item { Layout.fillHeight: true }
                        }
                    }
                }

                // 8. AGENDA / CONCLUSION / APPENDIX (mặc định)
                Rectangle {
                    visible: {
                        var l = String(slideData.layout || "agenda")
                        return l === "agenda" || l === "conclusion" || l === "appendix"
                    }
                    anchors.fill: parent
                    color: slideTheme.surface_color || "#232A33"
                    border.width: 1; border.color: slideTheme.border_color || "#3B4654"
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 12; spacing: 6
                        Repeater {
                            model: (slideData.bullets || []).slice(0, 7)
                            Text {
                                Layout.fillWidth: true
                                text: "▪  " + modelData
                                color: slideTheme.text_color || "#E6EDF3"
                                font.family: String(slideData.layout || "") === "appendix" ? "Consolas, DejaVu Sans Mono, monospace" : ""
                                font.pixelSize: 10
                                wrapMode: Text.WordWrap
                            }
                        }
                        Item { Layout.fillHeight: true }
                    }
                }
            }

            // Footer slide
            RowLayout {
                Layout.fillWidth: true
                Text {
                    Layout.fillWidth: true
                    text: slideData.source || "Industrial Report Studio"
                    color: slideTheme.muted_color || "#9BA7B4"
                    font.pixelSize: 9
                    elide: Text.ElideRight
                }
                Text {
                    text: String(slideIndex + 1).padStart(2, "0") + " / " + String(Math.max(1, totalSlides)).padStart(2, "0")
                    color: slideTheme.muted_color || "#9BA7B4"
                    font.family: "Consolas, DejaVu Sans Mono, monospace"
                    font.pixelSize: 9
                    font.weight: Font.Bold
                }
            }
        }
    }
}
