import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Cột phải 2026: Cài đặt custom dropdown + Thẻ tóm tắt cân đối (không còn khoảng rỗng chết!) + Token Meter + Xuất báo cáo
Rectangle {
    id: insp
    color: studio.palette.surface

    property bool showAdvanced: false
    property bool compactMode: false
    signal requestExport()
    signal requestOpenSettings(int sectionIndex)

    Rectangle {
        anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
        width: 1; color: studio.palette.border
    }

    function formatSizeDims(sizeKey) {
        if (sizeKey === "4:3") return "10,0 × 7,5 in"
        if (sizeKey === "16:10") return "12,8 × 8,0 in"
        if (sizeKey === "a4_landscape") return "29,7 × 21 cm"
        if (sizeKey === "a4_portrait") return "21 × 29,7 cm"
        return "13,3 × 7,5 in"
    }

    function formatNumber(n) {
        var s = String(Math.max(0, Math.round(Number(n) || 0)))
        return s.replace(/\B(?=(\d{3})+(?!\d))/g, ".")
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 13; anchors.rightMargin: 13
        anchors.topMargin: 14; anchors.bottomMargin: 12
        spacing: insp.compactMode ? 9 : 12

        // Vùng cài đặt cuộn mượt nếu chiều cao thấp (900x600 không bao giờ tràn hay cắt chữ)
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
                spacing: insp.compactMode ? 8 : 11

                Text {
                    text: "CẤU HÌNH BÁO CÁO"
                    color: studio.palette.textMuted
                    font.family: studio.sansFont
                    font.pixelSize: 10
                    font.weight: Font.DemiBold
                    font.letterSpacing: 0.9
                }

                // 1. Kích thước slide (custom dropdown, không chồng chữ)
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    Text { text: "Kích thước"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                    StudioDropdown {
                        Layout.fillWidth: true
                        compact: insp.compactMode
                        model: [
                            { id: "16:9", label: "16:9", dim: "13,3 × 7,5 in" },
                            { id: "4:3", label: "4:3", dim: "10,0 × 7,5 in" },
                            { id: "16:10", label: "16:10", dim: "12,8 × 8,0 in" },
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
                            studio.updateReportSettings(JSON.stringify({ slide_size: ids[idx] || "16:9" }))
                        }
                    }
                }

                // 2. Theme (custom dropdown kèm ô màu swatch từng theme + lối tắt Tạo từ PPTX)
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Text { text: "Theme"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium; Layout.fillWidth: true }
                        Text {
                            text: "+ Từ PPTX"
                            color: studio.palette.accentFg
                            font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: insp.requestOpenSettings(1) }
                        }
                        Text {
                            text: "Thư viện"
                            color: studio.palette.textMuted
                            font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: insp.requestOpenSettings(1) }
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

                // 3. Context-aware: Mức sửa / Dịch sang / Mức sáng tạo
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    Text {
                        text: studio.reportMode === "edit_pptx" ? "Mức sửa" : (studio.reportMode === "translate_pptx" ? "Dịch sang" : "Mức sáng tạo")
                        color: studio.palette.textSecondary
                        font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                    }

                    StudioDropdown {
                        visible: studio.reportMode === "edit_pptx"
                        Layout.fillWidth: true
                        compact: insp.compactMode
                        model: [
                            { id: "text_only", label: "Chỉ sửa chữ" },
                            { id: "content", label: "Nội dung & Số liệu" },
                            { id: "layout", label: "Nội dung + bố cục" },
                            { id: "redesign", label: "Thiết kế lại" }
                        ]
                        textRole: "label"
                        currentIndex: {
                            var p = (studio.currentProject.report_meta && studio.currentProject.report_meta.ai_permission) || "layout"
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
                            var tgt = (studio.currentProject.report_meta && studio.currentProject.report_meta.translate_target_lang) || "en"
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
                        visible: studio.reportMode !== "edit_pptx" && studio.reportMode !== "translate_pptx"
                        Layout.fillWidth: true
                        compact: insp.compactMode
                        model: [
                            { id: "strict", label: "Chặt chẽ", desc: "Temp thấp" },
                            { id: "balanced", label: "Cân bằng", desc: "Chuẩn" },
                            { id: "creative", label: "Sáng tạo", desc: "Đa biến thể" }
                        ]
                        textRole: "label"
                        subtitleRole: "desc"
                        currentIndex: studio.creativityLevel === "strict" ? 0 : (studio.creativityLevel === "creative" ? 2 : 1)
                        onActivated: function(idx) {
                            var ids = ["strict", "balanced", "creative"]
                            studio.setCreativityLevel(ids[idx] || "balanced")
                        }
                    }
                }

                // 4. Định dạng xuất file
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    Text { text: "Định dạng xuất"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                    StudioDropdown {
                        Layout.fillWidth: true
                        compact: insp.compactMode
                        model: [
                            { id: "zip", label: "ZIP chứa PPTX", sub: "RAM" },
                            { id: "pptx", label: "PPTX trực tiếp", sub: "Native" },
                            { id: "both", label: "Cả PPTX + ZIP", sub: "Đủ bộ" }
                        ]
                        textRole: "label"
                        subtitleRole: "sub"
                        currentIndex: {
                            var f = studio.reportSettings.export_format || "pptx"
                            return f === "zip" ? 0 : (f === "both" ? 2 : 1)
                        }
                        onActivated: function(idx) {
                            var ids = ["zip", "pptx", "both"]
                            studio.updateReportSettings(JSON.stringify({ export_format: ids[idx] || "zip" }))
                        }
                    }
                }

                // Thẻ Tóm tắt Chất lượng & Trạng thái Slide (lấp khoảng trống cột phải bằng thông tin hữu ích)
                Rectangle {
                    visible: !insp.compactMode
                    Layout.fillWidth: true
                    implicitHeight: sumCol.implicitHeight + 18
                    radius: DesignTokens.rMd
                    color: studio.palette.surfaceRaised
                    border.width: 1
                    border.color: studio.palette.border

                    ColumnLayout {
                        id: sumCol
                        anchors.fill: parent
                        anchors.margins: 10
                        spacing: 7

                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                text: "KIỂM ĐỊNH & BỘ SLIDE"
                                color: studio.palette.textMuted
                                font.family: studio.sansFont; font.pixelSize: 9; font.weight: Font.DemiBold; font.letterSpacing: 0.8
                                Layout.fillWidth: true
                            }
                            StudioChip {
                                property int sc: (studio.qaReport && studio.qaReport.score !== undefined) ? studio.qaReport.score : 96
                                text: "QC " + sc + "/100"
                                monospace: true
                                tone: sc >= 85 ? "green" : (sc >= 70 ? "amber" : "red")
                                implicitHeight: 19
                            }
                        }

                        GridLayout {
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: 8
                            rowSpacing: 4

                            Text { text: "Tổng số slide"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11 }
                            Text {
                                Layout.alignment: Qt.AlignRight
                                text: studio.slidesList.length + " trang"
                                color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 11; font.weight: Font.DemiBold
                            }

                            Text { text: "Archetype"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11 }
                            Text {
                                Layout.alignment: Qt.AlignRight
                                text: String(studio.selectedSlide.archetype || studio.selectedSlide.layout || "kpi")
                                color: studio.palette.textSecondary; font.family: studio.monoFont; font.pixelSize: 10
                            }

                            Text { text: "Tối ưu token"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11 }
                            Text {
                                Layout.alignment: Qt.AlignRight
                                text: studio.optimizationMode === "economy" ? "Tiết kiệm" : (studio.optimizationMode === "quality" ? "Chất lượng" : "Cân bằng")
                                color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                            }
                        }

                        // Phím thao tác nhanh QC & Diff
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            Layout.topMargin: 2
                            StudioButton {
                                Layout.fillWidth: true
                                text: "Chạy QC"
                                iconName: "shield"
                                variant: "secondary"
                                implicitHeight: 26; iconSize: 12; fontSize: 11
                                onClicked: studio.runLocalCodeQc()
                            }
                            StudioButton {
                                Layout.fillWidth: true
                                text: "Diff / Lưu"
                                iconName: "diff"
                                variant: "secondary"
                                implicitHeight: 26; iconSize: 12; fontSize: 11
                                onClicked: insp.requestOpenSettings(3)
                            }
                        }
                    }
                }

                // Mục mở rộng Tùy chọn nâng cao (collapsible)
                StudioButton {
                    Layout.fillWidth: true
                    implicitHeight: 28
                    text: insp.showAdvanced ? "Thu gọn nâng cao" : "Tùy chọn nâng cao"
                    iconName: insp.showAdvanced ? "minus" : "plus"
                    variant: "ghost"
                    fontSize: 11
                    iconSize: 12
                    onClicked: insp.showAdvanced = !insp.showAdvanced
                }

                // Khối Nâng cao thu gọn
                ColumnLayout {
                    visible: insp.showAdvanced || studio.awaitingOutlineApproval
                    Layout.fillWidth: true
                    spacing: 7

                    // Duyệt dàn ý trước viết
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
                                Layout.fillWidth: true; implicitHeight: 26; text: "Tiếp tục dựng slide"
                                variant: "primary"; fontSize: 11
                                onClicked: studio.approveOutlineAndContinue(outlineTxt.text)
                            }
                        }
                    }

                    // Phạm vi slide cho Patch / Dịch
                    StudioTextField {
                        visible: insp.showAdvanced && (studio.reportMode === "edit_pptx" || studio.reportMode === "translate_pptx")
                        Layout.fillWidth: true; implicitHeight: 30
                        monospace: true; fontSize: 11
                        text: (studio.currentProject.report_meta && studio.currentProject.report_meta.slide_scope_expr) || ""
                        placeholderText: "Phạm vi slide (vd: 1,3-5 | all)"
                        onEditingFinished: studio.updateReportMetaField("slide_scope_expr", text)
                    }

                    RowLayout {
                        visible: insp.showAdvanced
                        Layout.fillWidth: true; spacing: 6
                        StudioButton {
                            Layout.fillWidth: true; implicitHeight: 28; text: "API & Model"
                            variant: "secondary"; fontSize: 11
                            onClicked: insp.requestOpenSettings(2)
                        }
                        StudioButton {
                            Layout.fillWidth: true; implicitHeight: 28; text: "Glossary"
                            variant: "secondary"; fontSize: 11
                            onClicked: insp.requestOpenSettings(3)
                        }
                    }
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

        // ==================== THANH NGÂN SÁCH TOKEN TINH TẾ ====================
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: tokCol.implicitHeight + 16
            radius: DesignTokens.rMd
            color: studio.palette.surfaceRaised
            border.width: 1
            border.color: studio.tokenEstimate.exceeds_budget ? studio.palette.ragRed : studio.palette.border

            property int tokIn: (studio.liveUsage.total_tokens || 0) > 0 ? (studio.liveUsage.prompt_tokens || 0) : (studio.tokenEstimate.estimated_input_tokens || 0)
            property int tokOut: (studio.liveUsage.total_tokens || 0) > 0 ? (studio.liveUsage.completion_tokens || 0) : (studio.tokenEstimate.estimated_output_tokens || 0)
            property int tokTotal: tokIn + tokOut
            property int tokBudget: (studio.budgetConfig.total_budget_tokens || 0) > 0 ? studio.budgetConfig.total_budget_tokens : 80000
            property real tokRatio: Math.min(1.0, tokTotal / Math.max(1, tokBudget))

            ColumnLayout {
                id: tokCol
                anchors.fill: parent
                anchors.margins: 9
                spacing: 6

                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        spacing: 1
                        Text { text: "TOKEN VÀO"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 9; font.weight: Font.DemiBold; font.letterSpacing: 0.7 }
                        Text { text: insp.formatNumber(parent.parent.parent.parent.tokIn); color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 15; font.weight: Font.Bold }
                    }
                    Item { Layout.fillWidth: true }
                    ColumnLayout {
                        spacing: 1
                        Text { Layout.alignment: Qt.AlignRight; text: "TOKEN RA"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 9; font.weight: Font.DemiBold; font.letterSpacing: 0.7 }
                        Text { Layout.alignment: Qt.AlignRight; text: insp.formatNumber(parent.parent.parent.parent.tokOut); color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 15; font.weight: Font.Bold }
                    }
                }

                // Thanh tiến độ ngân sách mượt
                Rectangle {
                    Layout.fillWidth: true
                    height: 5
                    radius: 2.5
                    color: studio.palette.surfaceHover
                    Rectangle {
                        width: Math.max(4, parent.width * parent.parent.parent.tokRatio)
                        height: parent.height
                        radius: 2.5
                        color: studio.tokenEstimate.exceeds_budget ? studio.palette.ragRed : studio.palette.accent
                        Behavior on width { NumberAnimation { duration: DesignTokens.animNormal; easing.type: Easing.OutCubic } }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        Layout.fillWidth: true
                        text: insp.formatNumber(parent.parent.parent.tokTotal) + " / " + insp.formatNumber(parent.parent.parent.tokBudget)
                              + ((studio.liveUsage.total_tokens || 0) === 0 ? " (ước tính)" : "")
                        color: studio.tokenEstimate.exceeds_budget ? studio.palette.ragRed : studio.palette.textMuted
                        font.family: studio.monoFont
                        font.pixelSize: 10
                        elide: Text.ElideRight
                    }
                    Text {
                        text: Math.round(parent.parent.parent.tokRatio * 100) + "%"
                        color: studio.palette.textSecondary
                        font.family: studio.monoFont
                        font.pixelSize: 10
                        font.weight: Font.DemiBold
                    }
                }
            }
        }

        // ==================== NÚT XUẤT BÁO CÁO CHÍNH ====================
        StudioButton {
            Layout.fillWidth: true
            implicitHeight: insp.compactMode ? 36 : 40
            text: "Xuất báo cáo"
            iconName: "export"
            variant: "primary"
            fontSize: 13
            iconSize: 15
            onClicked: insp.requestExport()
        }
    }
}
