import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Cột phải gọn sạch: Cấu hình cốt lõi + QC/Diff + Token + Xuất file
Rectangle {
    id: insp
    color: studio.palette.surface

    property bool showAdvanced: false
    property bool showSkillSlots: false
    property bool compactMode: false
    signal requestExport()
    signal requestOpenSettings(int sectionIndex)

    Rectangle {
        anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
        width: 1; color: studio.palette.border
    }

    function formatSizeDims(sizeKey) {
        var w = Number(studio.reportSettings.slide_width_inches || 0)
        var h = Number(studio.reportSettings.slide_height_inches || 0)
        if (w > 0 && h > 0) return w.toFixed(1).replace(".", ",") + " × " + h.toFixed(1).replace(".", ",") + " in"
        if (sizeKey === "4:3") return "10 × 7,5 in"
        if (sizeKey === "16:10") return "12,8 × 8 in"
        if (sizeKey === "a4_landscape") return "29,7 × 21"
        if (sizeKey === "a4_portrait") return "21 × 29,7"
        return "13,3 × 7,5 in"
    }

    function formatNumber(n) {
        var s = String(Math.max(0, Math.round(Number(n) || 0)))
        return s.replace(/\B(?=(\d{3})+(?!\d))/g, ".")
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 12; anchors.rightMargin: 12
        anchors.topMargin: 12; anchors.bottomMargin: 12
        spacing: insp.compactMode ? 8 : 10

        Flickable {
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: width
            contentHeight: topCol.implicitHeight + 4
            clip: true
            ScrollBar.vertical: StudioScrollBar {}

            ColumnLayout {
                id: topCol
                width: parent.width
                spacing: insp.compactMode ? 8 : 10

                Text {
                    text: "CẤU HÌNH"
                    color: studio.palette.textMuted
                    font.family: studio.sansFont
                    font.pixelSize: 10
                    font.weight: Font.DemiBold
                    font.letterSpacing: 0.9
                }

                // 1. Kích thước
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    Text { text: "Kích thước"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                    StudioDropdown {
                        Layout.fillWidth: true
                        compact: insp.compactMode
                        model: [
                            { id: "16:9", label: "16:9", dim: "13,3 × 7,5 in" },
                            { id: "4:3", label: "4:3", dim: "10 × 7,5 in" },
                            { id: "16:10", label: "16:10", dim: "12,8 × 8 in" },
                            { id: "a4_landscape", label: "A4 ngang", dim: "29,7 × 21 cm" },
                            { id: "a4_portrait", label: "A4 dọc", dim: "21 × 29,7 cm" }
                        ]
                        textRole: "label"
                        subtitleRole: "dim"
                        trailingText: insp.formatSizeDims(studio.reportSettings.slide_size || "16:9")
                        currentIndex: {
                            var k = studio.reportSettings.slide_size || "16:9"
                            var ids = ["16:9", "4:3", "16:10", "a4_landscape", "a4_portrait"]
                            var idx = ids.indexOf(k)
                            return idx >= 0 ? idx : 0
                        }
                        onActivated: function(idx) {
                            var ids = ["16:9", "4:3", "16:10", "a4_landscape", "a4_portrait"]
                            studio.updateReportSettings(JSON.stringify({ slide_size: ids[idx] || "16:9", orientation: ids[idx] === "a4_portrait" ? "portrait" : "landscape" }))
                        }
                    }
                }

                // 2. Theme
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Text { text: "Theme"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium; Layout.fillWidth: true }
                        Text {
                            text: "+ PPTX"
                            color: studio.palette.accentFg
                            font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold
                            MouseArea {
                                id: fromPptxMa
                                anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: insp.requestOpenSettings(1)
                            }
                            ToolTip.visible: fromPptxMa.containsMouse
                            ToolTip.delay: 350
                            ToolTip.text: "Tạo theme từ PPTX / Thư viện theme"
                        }
                    }
                    StudioDropdown {
                        Layout.fillWidth: true
                        compact: insp.compactMode
                        model: studio.themesList
                        textRole: "name"
                        swatchRole: "accent_color"
                        swatchColor: studio.activeSlideTheme.accent_color || studio.palette.accent
                        currentIndex: {
                            var curId = studio.activeSlideTheme.id || ""
                            for (var i = 0; i < studio.themesList.length; i++)
                                if (studio.themesList[i].id === curId) return i
                            return 0
                        }
                        onActivated: function(idx) {
                            if (idx >= 0 && idx < studio.themesList.length)
                                studio.selectTheme(studio.themesList[idx].id)
                        }
                    }
                }

                // 3. Mức sửa / Dịch sang / Sáng tạo
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    Text {
                        text: studio.reportMode === "edit_pptx" ? "Mức sửa · Sáng tạo" : (studio.reportMode === "translate_pptx" ? "Dịch sang" : "Sáng tạo")
                        color: studio.palette.textSecondary
                        font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                    }

                    StudioDropdown {
                        visible: studio.reportMode === "edit_pptx"
                        Layout.fillWidth: true
                        compact: insp.compactMode
                        model: [
                            { id: "text_only", label: "Chỉ chữ" },
                            { id: "content", label: "Nội dung" },
                            { id: "layout", label: "Bố cục" },
                            { id: "redesign", label: "Thiết kế lại" }
                        ]
                        textRole: "label"
                        currentIndex: {
                            var p = (studio.projectMeta.report_meta && studio.projectMeta.report_meta.ai_permission) || "layout"
                            if (p === "text_only") return 0
                            if (p === "content") return 1
                            if (p === "redesign" || p === "full") return 3
                            return 2
                        }
                        onActivated: function(idx) {
                            var ids = ["text_only", "content", "layout", "redesign"]
                            studio.setAiPermission(ids[idx] || "layout")
                        }
                    }

                    StudioDropdown {
                        visible: studio.reportMode === "translate_pptx"
                        Layout.fillWidth: true
                        compact: insp.compactMode
                        model: studio.supportedLanguages
                        textRole: "name"
                        subtitleRole: "code"
                        currentIndex: {
                            var tgt = (studio.projectMeta.report_meta && studio.projectMeta.report_meta.translate_target_lang) || "en"
                            for (var i = 0; i < studio.supportedLanguages.length; i++)
                                if (studio.supportedLanguages[i].code === tgt) return i
                            return 1
                        }
                        onActivated: function(idx) {
                            if (idx >= 0 && idx < studio.supportedLanguages.length)
                                studio.setTranslateLanguages("auto", studio.supportedLanguages[idx].code)
                        }
                    }

                    StudioDropdown {
                        visible: studio.reportMode !== "translate_pptx"
                        Layout.fillWidth: true
                        compact: insp.compactMode
                        model: [
                            { id: "strict", label: "Chặt chẽ" },
                            { id: "balanced", label: "Cân bằng" },
                            { id: "creative", label: "Sáng tạo" }
                        ]
                        textRole: "label"
                        currentIndex: studio.creativityLevel === "strict" ? 0 : (studio.creativityLevel === "creative" ? 2 : 1)
                        onActivated: function(idx) {
                            var ids = ["strict", "balanced", "creative"]
                            studio.setCreativityLevel(ids[idx] || "balanced")
                        }
                    }
                }

                // 4. Định dạng xuất
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    Text { text: "Xuất file"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                    StudioDropdown {
                        Layout.fillWidth: true
                        compact: insp.compactMode
                        model: [
                            { id: "zip", label: "ZIP (PPTX)" },
                            { id: "pptx", label: "PPTX" },
                            { id: "both", label: "PPTX + ZIP" }
                        ]
                        textRole: "label"
                        currentIndex: {
                            var f = studio.reportSettings.export_format || "zip"
                            return f === "zip" ? 0 : (f === "both" ? 2 : 1)
                        }
                        onActivated: function(idx) {
                            var ids = ["zip", "pptx", "both"]
                            studio.updateReportSettings(JSON.stringify({ export_format: ids[idx] || "zip" }))
                        }
                    }
                }

                // 5. Chọn Kỹ năng theo loại slide / chức năng (gọn ít chữ, áp dụng thật & lưu bền vững)
                Rectangle {
                    id: skillSelectorCard
                    objectName: "skillSelectorCard"
                    Layout.fillWidth: true
                    implicitHeight: skCardCol.implicitHeight + 14
                    radius: DesignTokens.rMd
                    color: studio.palette.surfaceRaised
                    border.width: 1
                    border.color: studio.palette.border

                    ColumnLayout {
                        id: skCardCol
                        anchors.fill: parent
                        anchors.margins: 7
                        spacing: 5

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 5
                            Text {
                                text: "KỸ NĂNG"
                                color: studio.palette.textMuted
                                font.family: studio.sansFont; font.pixelSize: 9; font.weight: Font.DemiBold; font.letterSpacing: 0.8
                                Layout.fillWidth: true
                            }
                            StudioHelpTip {
                                title: "Kỹ năng theo chức năng"
                                text: "Chọn kỹ năng áp dụng cho từng nhóm slide/bước pipeline. Tự lưu và hiện rõ trong Nhật ký."
                                iconSize: 11
                            }
                            Text {
                                text: insp.showSkillSlots ? "Ẩn" : "Mở"
                                color: studio.palette.accentFg
                                font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: insp.showSkillSlots = !insp.showSkillSlots
                                }
                            }
                        }

                        ColumnLayout {
                            visible: insp.showSkillSlots
                            Layout.fillWidth: true
                            spacing: 4

                            Repeater {
                                model: studio.skillSlots
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 5

                                    Text {
                                        Layout.preferredWidth: 56
                                        text: modelData.short_label || modelData.label
                                        color: studio.palette.textSecondary
                                        font.family: studio.sansFont
                                        font.pixelSize: 10
                                        font.weight: Font.Medium
                                        elide: Text.ElideRight
                                    }

                                    StudioDropdown {
                                        objectName: "skillSlotDropdown_" + modelData.key
                                        Layout.fillWidth: true
                                        compact: true
                                        popupMinWidth: 215
                                        model: modelData.options || []
                                        textRole: "label"
                                        currentIndex: {
                                            var opts = modelData.options || []
                                            for (var i = 0; i < opts.length; i++)
                                                if (opts[i].id === modelData.selected_skill_id) return i
                                            return 0
                                        }
                                        onActivated: function(idx) {
                                            var opts = modelData.options || []
                                            if (idx >= 0 && idx < opts.length)
                                                studio.setSkillAssignment(modelData.key, opts[idx].id)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // Kiểm định & Diff thu gọn (không lặp số slide/archetype đã hiện ở sân khấu)
                Rectangle {
                    visible: !insp.compactMode
                    Layout.fillWidth: true
                    implicitHeight: qcCol.implicitHeight + 16
                    radius: DesignTokens.rMd
                    color: studio.palette.surfaceRaised
                    border.width: 1
                    border.color: studio.palette.border

                    ColumnLayout {
                        id: qcCol
                        anchors.fill: parent
                        anchors.margins: 8
                        spacing: 7

                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                text: "KIỂM ĐỊNH"
                                color: studio.palette.textMuted
                                font.family: studio.sansFont; font.pixelSize: 9; font.weight: Font.DemiBold; font.letterSpacing: 0.8
                                Layout.fillWidth: true
                            }
                            StudioChip {
                                property bool ran: Boolean(studio.qaReport && studio.qaReport.score !== undefined)
                                property int sc: ran ? studio.qaReport.score : 0
                                text: ran ? "QC " + sc : "Chưa QC"
                                monospace: true
                                tone: !ran ? "amber" : (sc >= 85 ? "green" : (sc >= 70 ? "amber" : "red"))
                                implicitHeight: 19
                                tooltipText: ran ? "Điểm kiểm định: " + sc + "/100" : "Chưa chạy kiểm định"
                            }
                        }

                        Text {
                            objectName: "evidenceSummary"
                            property var found: ((studio.qaReport && studio.qaReport.issues) || []).filter(function(i) { return i.category === "evidence" })
                            visible: found.length > 0
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            maximumLineCount: 4
                            elide: Text.ElideRight
                            color: studio.palette.ragAmber
                            font.family: studio.sansFont; font.pixelSize: 11
                            text: found.map(function(i) { return i.message }).join("\n")
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            StudioButton {
                                Layout.fillWidth: true
                                text: "Chạy QC"
                                iconName: "shield"
                                variant: "secondary"
                                implicitHeight: 26; iconSize: 12; fontSize: 11
                                tooltipText: "Kiểm tra mật độ chữ, tương phản & trích dẫn"
                                onClicked: studio.runLocalCodeQc()
                            }
                            StudioButton {
                                Layout.fillWidth: true
                                text: "Diff"
                                iconName: "diff"
                                variant: "secondary"
                                implicitHeight: 26; iconSize: 12; fontSize: 11
                                tooltipText: "Duyệt Diff & Glossary"
                                onClicked: insp.requestOpenSettings(3)
                            }
                        }
                    }
                }

                // Tùy chọn nâng cao (collapsible)
                StudioButton {
                    Layout.fillWidth: true
                    implicitHeight: 26
                    text: insp.showAdvanced ? "Thu gọn" : "Nâng cao"
                    iconName: insp.showAdvanced ? "minus" : "plus"
                    variant: "ghost"
                    fontSize: 11
                    iconSize: 12
                    onClicked: insp.showAdvanced = !insp.showAdvanced
                }

                ColumnLayout {
                    visible: insp.showAdvanced || studio.awaitingOutlineApproval
                    Layout.fillWidth: true
                    spacing: 7

                    Rectangle {
                        visible: studio.awaitingOutlineApproval
                        Layout.fillWidth: true; implicitHeight: 124; radius: DesignTokens.rMd
                        color: studio.palette.accentSoft; border.width: 1; border.color: studio.palette.accentBorder
                        ColumnLayout {
                            anchors.fill: parent; anchors.margins: 8; spacing: 5
                            Text { text: "Duyệt dàn ý"; color: studio.palette.accentFg; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Bold }
                            ScrollView {
                                Layout.fillWidth: true; Layout.fillHeight: true
                                TextArea {
                                    id: outlineTxt; text: studio.outlineDraft
                                    color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 10; wrapMode: TextArea.Wrap
                                    background: Rectangle { radius: 4; color: studio.palette.surface }
                                }
                            }
                            StudioButton {
                                Layout.fillWidth: true; implicitHeight: 26; text: "Tiếp tục"
                                variant: "primary"; fontSize: 11
                                onClicked: studio.approveOutlineAndContinue(outlineTxt.text)
                            }
                        }
                    }

                    StudioTextField {
                        visible: insp.showAdvanced && (studio.reportMode === "edit_pptx" || studio.reportMode === "translate_pptx")
                        Layout.fillWidth: true; implicitHeight: 28
                        monospace: true; fontSize: 11
                        text: (studio.projectMeta.report_meta && studio.projectMeta.report_meta.slide_scope_expr) || ""
                        placeholderText: "Slide: 1,3-5 | all"
                        onEditingFinished: studio.updateReportMetaField("slide_scope_expr", text)
                    }

                    RowLayout {
                        visible: insp.showAdvanced
                        Layout.fillWidth: true; spacing: 6
                        StudioButton {
                            Layout.fillWidth: true; implicitHeight: 28; text: "API"
                            iconName: "settings"
                            variant: "secondary"; fontSize: 11; iconSize: 12
                            onClicked: insp.requestOpenSettings(2)
                        }
                        StudioButton {
                            Layout.fillWidth: true; implicitHeight: 28; text: "Glossary"
                            iconName: "translate"
                            variant: "secondary"; fontSize: 11; iconSize: 12
                            onClicked: insp.requestOpenSettings(3)
                        }
                    }
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

        // ==================== NGÂN SÁCH TOKEN GỌN ====================
        Rectangle {
            objectName: "rightTokenCard"
            Layout.fillWidth: true
            implicitHeight: tokCol.implicitHeight + 14
            radius: DesignTokens.rMd
            color: studio.palette.surfaceRaised
            border.width: 1
            border.color: studio.tokenEstimate.exceeds_budget ? studio.palette.ragRed : studio.palette.border

            property int tokIn: (studio.liveUsage.total_tokens || 0) > 0 ? (studio.liveUsage.prompt_tokens || 0) : (studio.tokenEstimate.estimated_input_tokens || 0)
            property int tokOut: (studio.liveUsage.total_tokens || 0) > 0 ? (studio.liveUsage.completion_tokens || 0) : (studio.tokenEstimate.estimated_output_tokens || 0)
            property int tokTotal: tokIn + tokOut
            property int tokMaxOut: studio.appConfig.max_tokens || 16384
            property int tokBudget: (studio.budgetConfig.total_budget_tokens !== undefined) ? Number(studio.budgetConfig.total_budget_tokens) : 1000000
            property real tokRatio: tokBudget > 0 ? Math.min(1.0, tokTotal / Math.max(1, tokBudget)) : 0.0

            ColumnLayout {
                id: tokCol
                anchors.fill: parent
                anchors.margins: 8
                spacing: 5

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Text {
                        text: "NGÂN SÁCH TỔNG"
                        color: studio.palette.textMuted
                        font.family: studio.sansFont; font.pixelSize: 9; font.weight: Font.DemiBold; font.letterSpacing: 0.7
                        Layout.fillWidth: true
                    }
                    StudioHelpTip {
                        title: "Token đầu ra/lượt vs Ngân sách tổng"
                        text: "• Đầu ra tối đa mỗi lượt gọi (max_tokens): giới hạn AI sinh ra trong 1 lần gọi (mặc định 16.384, trần 65.536).\n• Ngân sách tổng: giới hạn cộng dồn (vào + ra) cho cả lượt chạy nhiều bước (mặc định 1.000.000 token)."
                        iconSize: 11
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        spacing: 1
                        Text { text: "VÀO"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 9; font.weight: Font.DemiBold; font.letterSpacing: 0.7 }
                        Text { text: insp.formatNumber(parent.parent.parent.parent.tokIn); color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 13; font.weight: Font.Bold }
                    }
                    Item { Layout.fillWidth: true }
                    ColumnLayout {
                        spacing: 1
                        Text { Layout.alignment: Qt.AlignRight; text: "RA"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 9; font.weight: Font.DemiBold; font.letterSpacing: 0.7 }
                        Text { Layout.alignment: Qt.AlignRight; text: insp.formatNumber(parent.parent.parent.parent.tokOut); color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 13; font.weight: Font.Bold }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 4
                    radius: 2
                    color: studio.palette.surfaceHover
                    Rectangle {
                        width: Math.max(4, parent.width * parent.parent.parent.tokRatio)
                        height: parent.height
                        radius: 2
                        color: studio.tokenEstimate.exceeds_budget ? studio.palette.ragRed : studio.palette.accent
                        Behavior on width { NumberAnimation { duration: DesignTokens.animNormal; easing.type: Easing.OutCubic } }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        Layout.fillWidth: true
                        text: parent.parent.parent.tokBudget > 0
                              ? (insp.formatNumber(parent.parent.parent.tokTotal) + " / " + insp.formatNumber(parent.parent.parent.tokBudget))
                              : (insp.formatNumber(parent.parent.parent.tokTotal) + " / ∞")
                        color: studio.tokenEstimate.exceeds_budget ? studio.palette.ragRed : studio.palette.textMuted
                        font.family: studio.monoFont
                        font.pixelSize: 10
                        elide: Text.ElideRight
                    }
                    Text {
                        visible: parent.parent.parent.tokBudget > 0
                        text: Math.round(parent.parent.parent.tokRatio * 100) + "%"
                        color: studio.palette.textSecondary
                        font.family: studio.monoFont
                        font.pixelSize: 10
                        font.weight: Font.DemiBold
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        Layout.fillWidth: true
                        text: "Đầu ra/lượt: " + insp.formatNumber(parent.parent.parent.tokMaxOut)
                        color: studio.palette.textMuted
                        font.family: studio.monoFont
                        font.pixelSize: 9
                        elide: Text.ElideRight
                    }
                    Text {
                        text: "Chỉnh"
                        color: studio.palette.accentFg
                        font.family: studio.sansFont; font.pixelSize: 9; font.weight: Font.DemiBold
                        MouseArea {
                            anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                            onClicked: insp.requestOpenSettings(2)
                        }
                    }
                }
            }
        }

        // ==================== NÚT XUẤT CHÍNH ====================
        StudioButton {
            Layout.fillWidth: true
            implicitHeight: insp.compactMode ? 36 : 38
            text: "Xuất báo cáo"
            iconName: "export"
            variant: "primary"
            fontSize: 13
            iconSize: 15
            tooltipText: "Xuất tệp " + String(studio.reportSettings.export_format || "zip").toUpperCase()
            onClicked: insp.requestExport()
        }
    }
}
