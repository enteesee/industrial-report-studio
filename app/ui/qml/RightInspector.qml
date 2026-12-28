import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Cột phải gọn sắc theo Demo v2: Cài đặt chính (Kích thước / Theme / Mức sửa / Xuất file) + Token + Nút Xuất báo cáo
Rectangle {
    id: insp
    color: studio.palette.surface

    property bool showAdvanced: false
    signal requestExport()
    signal requestOpenSettings(int sectionIndex)

    Rectangle {
        anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.left: parent.left
        width: 1; color: studio.palette.border
    }

    function formatSizeDims(sizeKey) {
        if (sizeKey === "4:3") return "10,00 × 7,50 in"
        if (sizeKey === "16:10") return "12,80 × 8,00 in"
        if (sizeKey === "a4_landscape") return "29,7 × 21,0 cm"
        if (sizeKey === "a4_portrait") return "21,0 × 29,7 cm"
        return "13,33 × 7,50 in"
    }

    function formatNumber(n) {
        var s = String(Math.max(0, Math.round(Number(n) || 0)))
        return s.replace(/\B(?=(\d{3})+(?!\d))/g, ".")
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 12

        Text {
            text: "CÀI ĐẶT"
            color: studio.palette.textMuted
            font.family: studio.sansFont
            font.pixelSize: 10
            font.weight: Font.Bold
            font.letterSpacing: 1.0
        }

        // 1. Kích thước slide
        ColumnLayout {
            Layout.fillWidth: true; spacing: 4
            Text { text: "Kích thước"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11 }
            ComboBox {
                id: sizeSelect
                Layout.fillWidth: true; implicitHeight: 36
                model: [
                    { id: "16:9", label: "16:9" },
                    { id: "4:3", label: "4:3" },
                    { id: "16:10", label: "16:10" },
                    { id: "a4_landscape", label: "A4 ngang" },
                    { id: "a4_portrait", label: "A4 dọc" }
                ]
                textRole: "label"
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
                background: Rectangle { radius: 6; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                contentItem: RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 24
                    Text { text: sizeSelect.displayText; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 12; font.weight: Font.DemiBold }
                    Item { Layout.fillWidth: true }
                    Text { text: insp.formatSizeDims(studio.reportSettings.slide_size || "16:9"); color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 10 }
                }
            }
        }

        // 2. Theme (bấm đổi trực tiếp hoặc mở Thư viện + Style Reference)
        ColumnLayout {
            Layout.fillWidth: true; spacing: 4
            Text { text: "Theme"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11 }
            ComboBox {
                id: themeSelect
                Layout.fillWidth: true; implicitHeight: 36
                model: studio.themesList
                textRole: "name"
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
                background: Rectangle { radius: 6; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                contentItem: RowLayout {
                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 24; spacing: 7
                    Rectangle { width: 10; height: 10; radius: 2; color: studio.activeSlideTheme.accent_color || studio.palette.accent }
                    Text { Layout.fillWidth: true; text: themeSelect.displayText; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 12; elide: Text.ElideRight }
                }
            }
        }

        // 3. Context-aware: Mức sửa (Patch 4 mức) / Ngôn ngữ đích (Dịch) / Sáng tạo (Tạo mới)
        ColumnLayout {
            Layout.fillWidth: true; spacing: 4
            Text {
                text: studio.reportMode === "edit_pptx" ? "Mức sửa" : (studio.reportMode === "translate_pptx" ? "Dịch sang" : "Mức sáng tạo")
                color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11
            }

            // 4 mức quyền sửa cho Patch
            ComboBox {
                id: permSelect
                visible: studio.reportMode === "edit_pptx"
                Layout.fillWidth: true; implicitHeight: 36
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
                background: Rectangle { radius: 6; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                contentItem: Text { leftPadding: 10; text: permSelect.displayText; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
            }

            // Chọn ngôn ngữ đích cho Dịch PPTX
            ComboBox {
                id: langSelect
                visible: studio.reportMode === "translate_pptx"
                Layout.fillWidth: true; implicitHeight: 36
                model: studio.supportedLanguages
                textRole: "name"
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
                background: Rectangle { radius: 6; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                contentItem: Text { leftPadding: 10; text: langSelect.displayText; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter }
            }

            // 3 mức sáng tạo cho Tạo từ file / Tạo từ mô tả (SPEC 22)
            ComboBox {
                id: creaSelect
                visible: studio.reportMode !== "edit_pptx" && studio.reportMode !== "translate_pptx"
                Layout.fillWidth: true; implicitHeight: 36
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
                background: Rectangle { radius: 6; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                contentItem: Text { leftPadding: 10; text: creaSelect.displayText; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter }
            }
        }

        // 4. Định dạng xuất file
        ColumnLayout {
            Layout.fillWidth: true; spacing: 4
            Text { text: "Xuất file"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11 }
            ComboBox {
                id: exportFmtSelect
                Layout.fillWidth: true; implicitHeight: 36
                model: [
                    { id: "zip", label: "ZIP chứa PPTX" },
                    { id: "pptx", label: "PPTX trực tiếp" },
                    { id: "both", label: "Cả PPTX + ZIP" }
                ]
                textRole: "label"
                currentIndex: {
                    var f = studio.reportSettings.export_format || "pptx"
                    return f === "zip" ? 0 : (f === "both" ? 2 : 1)
                }
                onActivated: function(idx) {
                    var ids = ["zip", "pptx", "both"]
                    studio.updateReportSettings(JSON.stringify({ export_format: ids[idx] || "zip" }))
                }
                background: Rectangle { radius: 6; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                contentItem: Text { leftPadding: 10; text: exportFmtSelect.displayText; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 12; verticalAlignment: Text.AlignVCenter }
            }
        }

        // Mục mở rộng Nâng cao (collapsible — SPEC 18: giữ màn hình chính thoáng sạch)
        Button {
            Layout.fillWidth: true; implicitHeight: 28
            background: Rectangle { radius: 5; color: parent.hovered ? studio.palette.surfaceHover : "transparent"; border.width: 1; border.color: studio.palette.border }
            contentItem: RowLayout {
                anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                Text { text: insp.showAdvanced ? "Thu gọn nâng cao" : "Tùy chọn nâng cao"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11; Layout.fillWidth: true }
                Text { text: insp.showAdvanced ? "−" : "+"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 12 }
            }
            onClicked: insp.showAdvanced = !insp.showAdvanced
        }

        // Khối Nâng cao thu gọn (Duyệt dàn ý, Diff Accept/Reject, Tối ưu token, Mở API/Skills)
        ColumnLayout {
            visible: insp.showAdvanced || studio.awaitingOutlineApproval
            Layout.fillWidth: true; spacing: 6

            // Duyệt dàn ý trước viết
            Rectangle {
                visible: studio.awaitingOutlineApproval
                Layout.fillWidth: true; implicitHeight: 118; radius: 5
                color: studio.palette.accentSoft; border.width: 1; border.color: studio.palette.accent
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 7; spacing: 4
                    Text { text: "Duyệt dàn ý"; color: studio.palette.accent; font.pixelSize: 10; font.weight: Font.Bold }
                    ScrollView {
                        Layout.fillWidth: true; Layout.fillHeight: true
                        TextArea {
                            id: outlineTxt; text: studio.outlineDraft
                            color: studio.palette.text; font.pixelSize: 10; wrapMode: TextArea.Wrap
                            background: Rectangle { radius: 3; color: studio.palette.surface }
                        }
                    }
                    Button {
                        Layout.fillWidth: true; implicitHeight: 24; text: "Tiếp tục dựng slide"
                        background: Rectangle { radius: 4; color: studio.palette.accent }
                        contentItem: Text { text: parent.text; color: "#111418"; font.pixelSize: 10; font.weight: Font.Bold; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                        onClicked: studio.approveOutlineAndContinue(outlineTxt.text)
                    }
                }
            }

            // Phạm vi slide & khóa khi mở Nâng cao (SPEC 14 & 15)
            TextField {
                visible: insp.showAdvanced && (studio.reportMode === "edit_pptx" || studio.reportMode === "translate_pptx")
                Layout.fillWidth: true; implicitHeight: 28
                text: (studio.currentProject.report_meta && studio.currentProject.report_meta.slide_scope_expr) || ""
                placeholderText: "Phạm vi slide (vd: 1,3-5 hoặc all)"
                color: studio.palette.text; placeholderTextColor: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 10
                background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                onEditingFinished: studio.updateReportMetaField("slide_scope_expr", text)
            }

            RowLayout {
                visible: insp.showAdvanced
                Layout.fillWidth: true; spacing: 5
                Button {
                    Layout.fillWidth: true; implicitHeight: 26; text: "API & Routing"
                    background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                    contentItem: Text { text: parent.text; color: studio.palette.text; font.pixelSize: 10; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                    onClicked: insp.requestOpenSettings(2)
                }
                Button {
                    Layout.fillWidth: true; implicitHeight: 26; text: "Diff / Glossary"
                    background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                    contentItem: Text { text: parent.text; color: studio.palette.text; font.pixelSize: 10; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                    onClicked: insp.requestOpenSettings(3)
                }
            }
        }

        Item { Layout.fillHeight: true }

        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.border }

        // 5. Thanh Token VÀO / RA (Mono rõ nét theo Demo v2)
        ColumnLayout {
            Layout.fillWidth: true; spacing: 6
            property int tokIn: (studio.liveUsage.total_tokens || 0) > 0 ? (studio.liveUsage.prompt_tokens || 0) : (studio.tokenEstimate.estimated_input_tokens || 0)
            property int tokOut: (studio.liveUsage.total_tokens || 0) > 0 ? (studio.liveUsage.completion_tokens || 0) : (studio.tokenEstimate.estimated_output_tokens || 0)
            property int tokTotal: tokIn + tokOut
            property int tokBudget: (studio.budgetConfig.total_budget_tokens || 0) > 0 ? studio.budgetConfig.total_budget_tokens : 80000

            RowLayout {
                Layout.fillWidth: true
                ColumnLayout {
                    spacing: 1
                    Text { text: "TOKEN VÀO"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 9; font.weight: Font.Bold }
                    Text { text: insp.formatNumber(parent.parent.parent.tokIn); color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 15; font.weight: Font.Bold }
                }
                Item { Layout.fillWidth: true }
                ColumnLayout {
                    spacing: 1
                    Text { Layout.alignment: Qt.AlignRight; text: "TOKEN RA"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 9; font.weight: Font.Bold }
                    Text { Layout.alignment: Qt.AlignRight; text: insp.formatNumber(parent.parent.parent.tokOut); color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 15; font.weight: Font.Bold }
                }
            }

            // Progress bar ngân sách gọn sắc
            Rectangle {
                Layout.fillWidth: true; height: 4; radius: 2
                color: studio.palette.surfaceAlt
                Rectangle {
                    width: Math.min(parent.width, parent.width * Math.min(1.0, parent.parent.tokTotal / Math.max(1, parent.parent.tokBudget)))
                    height: parent.height; radius: 2
                    color: studio.tokenEstimate.exceeds_budget ? studio.palette.ragRed : studio.palette.accent
                }
            }

            Text {
                text: insp.formatNumber(parent.tokTotal) + " / " + insp.formatNumber(parent.tokBudget) + " token"
                      + ((studio.liveUsage.total_tokens || 0) === 0 ? " (ước tính)" : "")
                color: studio.tokenEstimate.exceeds_budget ? studio.palette.ragRed : studio.palette.textMuted
                font.family: studio.monoFont; font.pixelSize: 10
            }
        }

        // 6. Nút Xuất báo cáo nổi bật (theo Demo v2)
        Button {
            Layout.fillWidth: true
            implicitHeight: 40
            text: "Xuất báo cáo"
            background: Rectangle {
                radius: 7
                color: parent.hovered ? studio.palette.accentHover : studio.palette.accent
            }
            contentItem: Text {
                text: parent.text
                color: "#111418"
                font.family: studio.sansFont
                font.pixelSize: 13
                font.weight: Font.Bold
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            onClicked: insp.requestExport()
        }
    }
}
