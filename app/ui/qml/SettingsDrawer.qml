import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

// Hộp thoại Cài đặt 2026: Kỹ năng .md (Agent Skills) | Style & Theme | API & Token | Dịch, Diff & Phiên bản
Dialog {
    id: dlg
    objectName: "settingsDrawer"
    title: ""
    modal: true
    width: Math.min(1040, parent ? parent.width - 36 : 1040)
    height: Math.min(736, parent ? parent.height - 36 : 736)
    anchors.centerIn: parent
    padding: 0

    property int activeSection: 0 // 0=Skills, 1=Style/Theme, 2=API/Budget, 3=Translate/Diff
    property string editingSkillId: ""
    property string similarityMode: "strict"
    property string selectedPptxPath: ""
    property string selectedPptxName: ""
    property int previewSlideIdx: 0 // 0=KPI, 1=Chart, 2=Table
    property bool showBeforeTheme: false
    property string exportThemeTargetId: ""
    property bool showExtractionDetails: true

    function extractFileName(rawUrl) {
        var s = String(rawUrl || "").replace(/\\/g, "/")
        var idx = s.lastIndexOf("/")
        return idx >= 0 ? s.slice(idx + 1) : s
    }

    property var activePreviewTheme: {
        var ex = studio.extractedStyle
        if (!ex || !ex.theme) return ({})
        if (dlg.showBeforeTheme && ex.before_theme) return ex.before_theme
        return ex.theme
    }

    onEditingSkillIdChanged: {
        if (editingSkillId && skillEditorArea) {
            skillEditorArea.text = studio.getSkillRawMarkdown(editingSkillId)
        }
    }

    onOpened: {
        if (!editingSkillId && studio.skillsList.length > 0) {
            editingSkillId = studio.skillsList[0].id
        }
    }

    background: Item {
        Rectangle {
            anchors.fill: parent
            anchors.margins: -6
            anchors.topMargin: 4
            anchors.bottomMargin: -10
            radius: DesignTokens.rXl + 4
            color: studio.palette.shadowColor
            opacity: 0.45
        }
        Rectangle {
            anchors.fill: parent
            radius: DesignTokens.rXl
            color: studio.palette.surface
            border.width: 1
            border.color: studio.palette.borderStrong
        }
    }

    FileDialog {
        id: importSkillDlg
        title: "Import Skill Markdown (.md) chuẩn Agent Skills"
        fileMode: FileDialog.OpenFiles
        nameFilters: ["Markdown Skills (*.md)"]
        onAccepted: studio.importSkillPaths(selectedFiles)
    }

    FileDialog {
        id: exportSkillDlg
        title: "Xuất Skill (.md)"
        fileMode: FileDialog.SaveFile
        defaultSuffix: "md"
        nameFilters: ["Markdown (*.md)"]
        onAccepted: if (dlg.editingSkillId) studio.exportSkillTo(dlg.editingSkillId, selectedFile)
    }

    FileDialog {
        id: pptxThemeFileDlg
        title: "Chọn file PowerPoint (.pptx) hoặc .zip chứa 1 PPTX để tạo theme"
        fileMode: FileDialog.OpenFile
        nameFilters: studio.pptxOrZipFileFilters
        onAccepted: {
            dlg.selectedPptxPath = String(selectedFile)
            dlg.selectedPptxName = dlg.extractFileName(selectedFile)
            dlg.showBeforeTheme = false
        }
    }

    FileDialog {
        id: styleRefFilesDlg
        title: "Chọn ảnh mẫu, PPTX hoặc gói .zip mẫu phong cách (Pillow / Vision)"
        fileMode: FileDialog.OpenFiles
        nameFilters: studio.styleRefFileFilters
        onAccepted: studio.analyzeStyleReferenceFiles(selectedFiles, "inspired")
    }

    FileDialog {
        id: exportThemeJsonDlg
        title: "Xuất theme.json"
        fileMode: FileDialog.SaveFile
        defaultSuffix: "json"
        nameFilters: ["Theme JSON (*.json)"]
        onAccepted: studio.exportThemeByIdTo(dlg.exportThemeTargetId, selectedFile)
    }

    FileDialog {
        id: importThemeJsonDlg
        title: "Nhập theme.json"
        fileMode: FileDialog.OpenFile
        nameFilters: ["Theme JSON (*.json)"]
        onAccepted: studio.importThemeJsonFrom(selectedFile)
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // ==================== HEADER HỘP THOẠI ====================
        Rectangle {
            Layout.fillWidth: true
            height: 54
            color: studio.palette.surfaceRaised
            radius: DesignTokens.rXl

            // Vuông góc phần đáy header
            Rectangle {
                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                height: 12; color: parent.color
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 16; anchors.rightMargin: 12
                spacing: 12

                Rectangle {
                    width: 28; height: 28; radius: 7
                    color: studio.palette.accentSoft
                    border.width: 1; border.color: studio.palette.accentBorder
                    IconGlyph { anchors.centerIn: parent; name: "settings"; width: 15; height: 15; strokeColor: studio.palette.accentFg }
                }

                Text {
                    text: "Cài đặt & Nâng cao"
                    color: studio.palette.text
                    font.family: studio.sansFont
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    font.letterSpacing: -0.2
                }

                Item { Layout.fillWidth: true }

                StudioSegmented {
                    compact: true
                    items: ["Kỹ năng .md", "Style & Theme", "API & Token", "Dịch / Diff"]
                    currentIndex: dlg.activeSection
                    onActivated: function(idx) { dlg.activeSection = idx }
                }

                StudioButton {
                    iconName: "x"
                    variant: "ghost"
                    implicitWidth: 28; implicitHeight: 28; iconSize: 15
                    onClicked: dlg.close()
                }
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.border }

        // ==================== TAB 0: AGENT SKILLS .MD MANAGER (SPEC 20) ====================
        RowLayout {
            visible: dlg.activeSection === 0
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.margins: 14; spacing: 14

            ColumnLayout {
                Layout.preferredWidth: 325; Layout.fillHeight: true; spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 2
                        Text { text: "Kỹ năng .md (Agent Skills)"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold }
                        Text { text: "Chỉ dẫn văn bản · Progressive disclosure"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11 }
                    }
                    StudioButton {
                        text: "Import .md"
                        iconName: "plus"
                        variant: "primary"
                        implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 10
                        onClicked: importSkillDlg.open()
                    }
                }

                ListView {
                    Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 6
                    model: studio.skillsList
                    ScrollBar.vertical: StudioScrollBar {}

                    delegate: Rectangle {
                        width: ListView.view.width
                        height: 68
                        radius: DesignTokens.rMd
                        property bool sel: dlg.editingSkillId === modelData.id
                        color: sel
                               ? (skMa.containsMouse ? studio.palette.selectedHoverBg : studio.palette.selectedBg)
                               : (skMa.containsMouse ? studio.palette.surfaceHover : studio.palette.surfaceRaised)
                        border.width: 1
                        border.color: sel ? studio.palette.selectedBorder : studio.palette.border

                        Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 10; anchors.rightMargin: 10
                            spacing: 10

                            StudioSwitch {
                                checked: Boolean(modelData.enabled)
                                onToggled: function(val) { studio.toggleSkillEnabled(modelData.id, val) }
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 3

                                RowLayout {
                                    Layout.fillWidth: true; spacing: 6
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.name || modelData.filename
                                        color: studio.palette.text
                                        font.family: studio.sansFont; font.pixelSize: 12; font.weight: Font.DemiBold
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        text: "~" + (modelData.estimated_tokens || 0) + "t"
                                        color: studio.palette.textMuted
                                        font.family: studio.monoFont; font.pixelSize: 10
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true; spacing: 6
                                    StudioChip {
                                        text: (modelData.steps || []).join(",")
                                        monospace: true
                                        tone: sel ? "accent" : "neutral"
                                        implicitHeight: 18
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.source_label || ""
                                        color: modelData.source === "user" ? studio.palette.accentFg : studio.palette.textMuted
                                        font.family: studio.sansFont; font.pixelSize: 10
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        visible: (modelData.errors && modelData.errors.length > 0) || (modelData.warnings && modelData.warnings.length > 0)
                                        text: (modelData.errors && modelData.errors.length > 0) ? "LỖI" : "CẢNH BÁO"
                                        color: (modelData.errors && modelData.errors.length > 0) ? studio.palette.ragRed : studio.palette.ragAmber
                                        font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.Bold
                                    }
                                    Text {
                                        text: "P" + (modelData.priority || 50)
                                        color: studio.palette.textMuted
                                        font.family: studio.monoFont; font.pixelSize: 10
                                    }
                                }
                            }
                        }

                        MouseArea {
                            id: skMa
                            anchors.fill: parent
                            anchors.leftMargin: 48
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                dlg.editingSkillId = modelData.id
                                skillEditorArea.text = studio.getSkillRawMarkdown(modelData.id)
                            }
                        }
                    }
                }
            }

            Rectangle { Layout.fillHeight: true; width: 1; color: studio.palette.borderSubtle }

            ColumnLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 8

                RowLayout {
                    Layout.fillWidth: true; spacing: 6
                    Text {
                        Layout.fillWidth: true
                        text: dlg.editingSkillId ? dlg.editingSkillId : "Chọn 1 skill để xem / sửa"
                        color: studio.palette.text
                        font.family: studio.monoFont; font.pixelSize: 12; font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }
                    StudioButton {
                        enabled: dlg.editingSkillId.length > 0
                        text: "Nhân bản"; iconName: "copy"; variant: "secondary"
                        implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                        onClicked: studio.duplicateSkillById(dlg.editingSkillId)
                    }
                    StudioButton {
                        enabled: dlg.editingSkillId.length > 0
                        text: "Xuất .md"; iconName: "export"; variant: "secondary"
                        implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                        onClicked: exportSkillDlg.open()
                    }
                    StudioButton {
                        enabled: dlg.editingSkillId.indexOf("user_") === 0
                        text: "Xóa"; variant: "danger"
                        implicitHeight: 28; fontSize: 11; horizontalPadding: 9
                        onClicked: { studio.deleteUserSkillById(dlg.editingSkillId); dlg.editingSkillId = ""; skillEditorArea.text = "" }
                    }
                    StudioButton {
                        enabled: dlg.editingSkillId.length > 0
                        text: "Lưu"; iconName: "save"; variant: "primary"
                        implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 11
                        onClicked: studio.saveEditedSkill(dlg.editingSkillId, skillEditorArea.text)
                    }
                }

                Rectangle {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    radius: DesignTokens.rMd
                    color: studio.palette.bg
                    border.width: 1; border.color: studio.palette.border
                    clip: true

                    ScrollView {
                        anchors.fill: parent
                        anchors.margins: 2
                        ScrollBar.vertical: StudioScrollBar {}
                        TextArea {
                            id: skillEditorArea
                            color: studio.palette.text
                            selectionColor: DesignTokens.withAlpha(studio.palette.accent, 0.3)
                            font.family: studio.monoFont
                            font.pixelSize: 11
                            wrapMode: TextArea.Wrap
                            padding: 10
                            background: Item {}
                        }
                    }
                }
            }
        }

        // ==================== TAB 1: TẠO THEME TỪ PPTX & THƯ VIỆN THEME (SPEC 16) ====================
        Flickable {
            visible: dlg.activeSection === 1
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: width; contentHeight: stCol.implicitHeight + 28; clip: true
            ScrollBar.vertical: StudioScrollBar {}

            ColumnLayout {
                id: stCol
                width: parent.width - 28; x: 14; y: 14; spacing: 14

                // -------- KHỐI 1: STUDIO TẠO THEME TỪ FILE PPTX + PROMPT TÙY CHỌN --------
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: pptxStudioCol.implicitHeight + 24
                    radius: DesignTokens.rLg
                    color: studio.palette.surfaceRaised
                    border.width: 1
                    border.color: studio.palette.border

                    ColumnLayout {
                        id: pptxStudioCol
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 11

                        // Header + hành động phụ (Ảnh mẫu, Nhập/Xuất JSON)
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Rectangle {
                                width: 28; height: 28; radius: 7
                                color: studio.palette.accentSoft
                                border.width: 1; border.color: studio.palette.accentBorder
                                IconGlyph { anchors.centerIn: parent; name: "palette"; width: 15; height: 15; strokeColor: studio.palette.accentFg }
                            }

                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 1
                                Text {
                                    text: "Tạo theme từ PPTX"
                                    color: studio.palette.text
                                    font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold
                                }
                                Text {
                                    text: "Prompt trống = trích nguyên bản 0 token · Hỗ trợ .pptx hoặc .zip chứa PPTX (" + studio.corporateZipHint + ")"
                                    color: studio.palette.textMuted
                                    font.family: studio.sansFont; font.pixelSize: 11
                                    elide: Text.ElideRight
                                    Layout.fillWidth: true
                                }
                            }

                            StudioButton {
                                text: "Ảnh mẫu"
                                iconName: "image"
                                variant: "ghost"
                                implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                                tooltipText: "Trích bảng màu từ ảnh mẫu (Pillow / Vision)"
                                onClicked: styleRefFilesDlg.open()
                            }
                            StudioButton {
                                text: "Nhập JSON"
                                iconName: "import"
                                variant: "secondary"
                                implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                                onClicked: importThemeJsonDlg.open()
                            }
                            StudioButton {
                                text: "Xuất JSON"
                                iconName: "export"
                                variant: "secondary"
                                implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                                onClicked: {
                                    dlg.exportThemeTargetId = (studio.extractedStyle && studio.extractedStyle.theme) ? "__extracted__" : ""
                                    exportThemeJsonDlg.open()
                                }
                            }
                        }

                        // Thanh nhập: Chọn file .pptx + Ô prompt tùy chọn + Mức giống + Nút Phân tích
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            StudioButton {
                                text: dlg.selectedPptxName.length > 0 ? dlg.selectedPptxName : "Chọn .pptx / .zip"
                                iconName: "slide"
                                variant: dlg.selectedPptxName.length > 0 ? "accentSoft" : "secondary"
                                implicitHeight: 34
                                Layout.preferredWidth: Math.min(204, Math.max(140, implicitWidth))
                                fontSize: 11; iconSize: 13; horizontalPadding: 10
                                tooltipText: dlg.selectedPptxPath || "Chọn file PowerPoint (.pptx) hoặc .zip chứa 1 PPTX để trích hệ thiết kế"
                                onClicked: pptxThemeFileDlg.open()
                            }

                            StudioTextField {
                                id: themePromptInput
                                Layout.fillWidth: true
                                implicitHeight: 34
                                fontSize: 11
                                placeholderText: "Prompt tùy chọn (trống = giữ nguyên bản; vd: đổi accent xanh lam, nền sáng, bo góc 8px)..."
                                onAccepted: {
                                    if (dlg.selectedPptxPath.length > 0 && !studio.isAnalyzingStyle) {
                                        dlg.showBeforeTheme = false
                                        studio.analyzeThemeFromPptx(dlg.selectedPptxPath, themePromptInput.text, dlg.similarityMode)
                                    }
                                }
                            }

                            StudioDropdown {
                                implicitWidth: 124; compact: true
                                model: [
                                    { v: "strict", label: "Giống chặt" },
                                    { v: "inspired", label: "Cảm hứng" },
                                    { v: "colors_only", label: "Chỉ lấy màu" }
                                ]
                                textRole: "label"
                                currentIndex: dlg.similarityMode === "strict" ? 0 : (dlg.similarityMode === "colors_only" ? 2 : 1)
                                onActivated: function(idx) {
                                    var vals = ["strict", "inspired", "colors_only"]
                                    dlg.similarityMode = vals[idx] || "strict"
                                }
                            }

                            StudioButton {
                                text: studio.isAnalyzingStyle ? "Đang phân tích..." : "Phân tích"
                                iconName: studio.isAnalyzingStyle ? "refresh" : "play"
                                variant: "primary"
                                enabled: dlg.selectedPptxPath.length > 0 && !studio.isAnalyzingStyle
                                implicitHeight: 34; fontSize: 11; iconSize: 12; horizontalPadding: 14
                                onClicked: {
                                    dlg.showBeforeTheme = false
                                    studio.analyzeThemeFromPptx(dlg.selectedPptxPath, themePromptInput.text, dlg.similarityMode)
                                }
                            }
                        }

                        // -------- KHỐI PREVIEW SLIDE THẬT (KPI / CHART / TABLE) + CHỈNH TOKEN CƠ BẢN --------
                        Rectangle {
                            visible: Boolean(studio.extractedStyle && studio.extractedStyle.theme)
                            Layout.fillWidth: true
                            implicitHeight: studioBodyRow.implicitHeight + 20
                            radius: DesignTokens.rMd
                            color: studio.palette.surface
                            border.width: 1
                            border.color: studio.palette.accentBorder

                            RowLayout {
                                id: studioBodyRow
                                anchors.fill: parent
                                anchors.margins: 10
                                spacing: 14

                                // CỘT TRÁI: Xem trước trên slide mẫu thật KPI / Chart / Table + So sánh trước/sau + Báo cáo trích xuất
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 55
                                    spacing: 8

                                    // Thanh công cụ preview: KPI | Biểu đồ | Bảng + (Sau AI | Gốc PPTX) + WCAG badge
                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 6

                                        StudioSegmented {
                                            compact: true
                                            items: ["KPI", "Biểu đồ", "Bảng"]
                                            currentIndex: dlg.previewSlideIdx
                                            onActivated: function(idx) { dlg.previewSlideIdx = idx }
                                        }

                                        StudioSegmented {
                                            visible: Boolean(studio.extractedStyle && studio.extractedStyle.ai_refined)
                                            compact: true
                                            items: ["Sau AI", "Gốc PPTX"]
                                            currentIndex: dlg.showBeforeTheme ? 1 : 0
                                            onActivated: function(idx) { dlg.showBeforeTheme = (idx === 1) }
                                        }

                                        Item { Layout.fillWidth: true }

                                        StudioChip {
                                            property var wcag: (studio.extractedStyle && studio.extractedStyle.wcag_summary) || ({})
                                            property bool ok: Boolean(wcag.passed)
                                            text: ok
                                                  ? ("WCAG AA · " + Number(wcag.text_ratio || 4.5).toFixed(1) + ":1")
                                                  : ("Sửa WCAG · " + Number(wcag.text_ratio || 0).toFixed(1) + ":1")
                                            tone: ok ? "green" : "amber"
                                            monospace: true
                                            clickable: !ok
                                            implicitHeight: 22
                                            onClicked: studio.autoFixExtractedContrast()
                                        }
                                    }

                                    // Sân khấu SlidePreview thật render ở độ phân giải chuẩn 820×461 rồi scale mượt (0 cắt chữ, 100% khớp stage)
                                    Rectangle {
                                        id: previewStageBox
                                        Layout.fillWidth: true
                                        implicitHeight: 260
                                        radius: DesignTokens.rMd
                                        color: studio.palette.stageBg
                                        border.width: 1
                                        border.color: studio.palette.border
                                        clip: true

                                        SlidePreview {
                                            width: 820
                                            height: 461
                                            anchors.centerIn: parent
                                            scale: Math.min((previewStageBox.width - 10) / 820.0, (previewStageBox.height - 10) / 461.0)
                                            transformOrigin: Item.Center
                                            slideData: (studio.themePreviewSlides && studio.themePreviewSlides[dlg.previewSlideIdx]) || ({})
                                            slideTheme: dlg.activePreviewTheme
                                            slideIndex: dlg.previewSlideIdx
                                            totalSlides: 3
                                            slideSizeKey: "16:9"
                                        }
                                    }

                                    // Thông báo ngắn + Diff trước/sau + Báo cáo trích được / không trích được
                                    Rectangle {
                                        Layout.fillWidth: true
                                        implicitHeight: reportCol.implicitHeight + 16
                                        radius: DesignTokens.rSm
                                        color: studio.palette.surfaceAlt
                                        border.width: 1
                                        border.color: studio.palette.border

                                        ColumnLayout {
                                            id: reportCol
                                            anchors.left: parent.left
                                            anchors.right: parent.right
                                            anchors.top: parent.top
                                            anchors.margins: 8
                                            spacing: 5

                                            RowLayout {
                                                Layout.fillWidth: true; spacing: 6
                                                Text {
                                                    Layout.fillWidth: true
                                                    Layout.preferredWidth: 1
                                                    text: studio.extractedStyle.vision_notice || "Đã trích xuất theme."
                                                    color: studio.palette.textSecondary
                                                    font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium
                                                    wrapMode: Text.Wrap
                                                    lineHeight: 1.2
                                                }
                                                StudioChip {
                                                    Layout.alignment: Qt.AlignTop
                                                    visible: Boolean(studio.extractedStyle && studio.extractedStyle.usage && studio.extractedStyle.usage.total_tokens > 0)
                                                    text: String((studio.extractedStyle.usage && studio.extractedStyle.usage.total_tokens) || 0) + " tok"
                                                    monospace: true; tone: "accent"; implicitHeight: 18
                                                }
                                                StudioChip {
                                                    Layout.alignment: Qt.AlignTop
                                                    visible: Boolean(studio.extractedStyle && (!studio.extractedStyle.usage || studio.extractedStyle.usage.total_tokens === 0))
                                                    text: "0 token"
                                                    monospace: true; tone: "green"; implicitHeight: 18
                                                }
                                            }

                                            // Diff token trước / sau gọn (tối đa 4 chip chính + badge tổng số thay đổi)
                                            Flow {
                                                visible: Boolean(studio.extractedStyle && studio.extractedStyle.token_diff && studio.extractedStyle.token_diff.length > 0)
                                                Layout.fillWidth: true
                                                spacing: 5
                                                Repeater {
                                                    model: (studio.extractedStyle && studio.extractedStyle.token_diff) ? studio.extractedStyle.token_diff.slice(0, 4) : []
                                                    StudioChip {
                                                        text: (modelData.label || modelData.field) + ": " + String(modelData.before) + " → " + String(modelData.after)
                                                        monospace: true
                                                        tone: "accent"
                                                        implicitHeight: 19
                                                    }
                                                }
                                                StudioChip {
                                                    visible: Boolean(studio.extractedStyle && studio.extractedStyle.token_diff && studio.extractedStyle.token_diff.length > 4)
                                                    text: "+" + String((studio.extractedStyle.token_diff ? studio.extractedStyle.token_diff.length : 0) - 4) + " token"
                                                    monospace: true
                                                    tone: "neutral"
                                                    implicitHeight: 19
                                                }
                                            }

                                            // Tóm tắt phần trích được / không trích được
                                            RowLayout {
                                                visible: Boolean(
                                                    studio.extractedStyle && studio.extractedStyle.extraction_report
                                                    && ((studio.extractedStyle.extraction_report.extracted && studio.extractedStyle.extraction_report.extracted.length > 0)
                                                        || (studio.extractedStyle.extraction_report.missing && studio.extractedStyle.extraction_report.missing.length > 0))
                                                )
                                                Layout.fillWidth: true
                                                spacing: 12

                                                ColumnLayout {
                                                    Layout.fillWidth: true
                                                    Layout.preferredWidth: 55
                                                    Layout.alignment: Qt.AlignTop
                                                    spacing: 3
                                                    Text {
                                                        Layout.fillWidth: true
                                                        text: "TRÍCH ĐƯỢC"
                                                        color: studio.palette.ragGreen
                                                        font.family: studio.sansFont; font.pixelSize: 9; font.weight: Font.Bold; font.letterSpacing: 0.6
                                                        wrapMode: Text.Wrap
                                                    }
                                                    Repeater {
                                                        model: (studio.extractedStyle && studio.extractedStyle.extraction_report && studio.extractedStyle.extraction_report.extracted)
                                                               ? studio.extractedStyle.extraction_report.extracted.slice(0, 3) : []
                                                        Text {
                                                            Layout.fillWidth: true
                                                            text: "· " + String(modelData)
                                                            color: studio.palette.textSecondary
                                                            font.family: studio.sansFont; font.pixelSize: 10
                                                            wrapMode: Text.Wrap
                                                            lineHeight: 1.2
                                                        }
                                                    }
                                                }

                                                ColumnLayout {
                                                    Layout.fillWidth: true
                                                    Layout.preferredWidth: 45
                                                    Layout.alignment: Qt.AlignTop
                                                    spacing: 3
                                                    visible: Boolean(studio.extractedStyle && studio.extractedStyle.extraction_report && studio.extractedStyle.extraction_report.missing && studio.extractedStyle.extraction_report.missing.length > 0)
                                                    Text {
                                                        Layout.fillWidth: true
                                                        text: "KHÔNG TRÍCH ĐƯỢC / MẶC ĐỊNH"
                                                        color: studio.palette.textMuted
                                                        font.family: studio.sansFont; font.pixelSize: 9; font.weight: Font.Bold; font.letterSpacing: 0.6
                                                        wrapMode: Text.Wrap
                                                    }
                                                    Repeater {
                                                        model: (studio.extractedStyle && studio.extractedStyle.extraction_report && studio.extractedStyle.extraction_report.missing)
                                                               ? studio.extractedStyle.extraction_report.missing.slice(0, 3) : []
                                                        Text {
                                                            Layout.fillWidth: true
                                                            text: "· " + String(modelData)
                                                            color: studio.palette.textMuted
                                                            font.family: studio.sansFont; font.pixelSize: 10
                                                            wrapMode: Text.Wrap
                                                            lineHeight: 1.2
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }

                                // CỘT PHẢI: Đặt tên, chỉnh token cơ bản (Nền, Bề mặt, Chữ, Accent, Font, Bo góc) & Lưu / Áp dụng
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 45
                                    spacing: 8

                                    ColumnLayout {
                                        Layout.fillWidth: true; spacing: 3
                                        Text { text: "Tên theme"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold }
                                        StudioTextField {
                                            id: themeNameField
                                            Layout.fillWidth: true; implicitHeight: 30; fontSize: 12
                                            text: (studio.extractedStyle.theme && studio.extractedStyle.theme.name) || ""
                                            placeholderText: "Đặt tên theme tùy chỉnh..."
                                            onEditingFinished: studio.updateExtractedStyleField("name", text)
                                        }
                                    }

                                    // 4 màu cốt lõi (kèm ô màu swatch sống)
                                    GridLayout {
                                        Layout.fillWidth: true
                                        columns: 2
                                        columnSpacing: 8
                                        rowSpacing: 7

                                        // Màu nền
                                        ColumnLayout {
                                            Layout.fillWidth: true; spacing: 3
                                            Text { text: "Màu nền"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                                            RowLayout {
                                                Layout.fillWidth: true; spacing: 5
                                                Rectangle {
                                                    width: 24; height: 28; radius: 5
                                                    color: (studio.extractedStyle.theme && studio.extractedStyle.theme.bg_color) || "#11151B"
                                                    border.width: 1; border.color: studio.palette.borderStrong
                                                }
                                                StudioTextField {
                                                    Layout.fillWidth: true; implicitHeight: 28; monospace: true; fontSize: 10
                                                    text: (studio.extractedStyle.theme && studio.extractedStyle.theme.bg_color) || ""
                                                    placeholderText: "#11151B"
                                                    onEditingFinished: studio.updateExtractedStyleField("bg_color", text)
                                                }
                                            }
                                        }

                                        // Màu bề mặt
                                        ColumnLayout {
                                            Layout.fillWidth: true; spacing: 3
                                            Text { text: "Màu bề mặt"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                                            RowLayout {
                                                Layout.fillWidth: true; spacing: 5
                                                Rectangle {
                                                    width: 24; height: 28; radius: 5
                                                    color: (studio.extractedStyle.theme && studio.extractedStyle.theme.surface_color) || "#181E27"
                                                    border.width: 1; border.color: studio.palette.borderStrong
                                                }
                                                StudioTextField {
                                                    Layout.fillWidth: true; implicitHeight: 28; monospace: true; fontSize: 10
                                                    text: (studio.extractedStyle.theme && studio.extractedStyle.theme.surface_color) || ""
                                                    placeholderText: "#181E27"
                                                    onEditingFinished: studio.updateExtractedStyleField("surface_color", text)
                                                }
                                            }
                                        }

                                        // Màu chữ chính
                                        ColumnLayout {
                                            Layout.fillWidth: true; spacing: 3
                                            Text { text: "Màu chữ"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                                            RowLayout {
                                                Layout.fillWidth: true; spacing: 5
                                                Rectangle {
                                                    width: 24; height: 28; radius: 5
                                                    color: (studio.extractedStyle.theme && studio.extractedStyle.theme.text_color) || "#F1F5F9"
                                                    border.width: 1; border.color: studio.palette.borderStrong
                                                }
                                                StudioTextField {
                                                    Layout.fillWidth: true; implicitHeight: 28; monospace: true; fontSize: 10
                                                    text: (studio.extractedStyle.theme && studio.extractedStyle.theme.text_color) || ""
                                                    placeholderText: "#F1F5F9"
                                                    onEditingFinished: studio.updateExtractedStyleField("text_color", text)
                                                }
                                            }
                                        }

                                        // Màu nhấn Accent
                                        ColumnLayout {
                                            Layout.fillWidth: true; spacing: 3
                                            Text { text: "Màu nhấn"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                                            RowLayout {
                                                Layout.fillWidth: true; spacing: 5
                                                Rectangle {
                                                    width: 24; height: 28; radius: 5
                                                    color: (studio.extractedStyle.theme && studio.extractedStyle.theme.accent_color) || "#F07822"
                                                    border.width: 1; border.color: studio.palette.borderStrong
                                                }
                                                StudioTextField {
                                                    Layout.fillWidth: true; implicitHeight: 28; monospace: true; fontSize: 10
                                                    text: (studio.extractedStyle.theme && studio.extractedStyle.theme.accent_color) || ""
                                                    placeholderText: "#F07822"
                                                    onEditingFinished: studio.updateExtractedStyleField("accent_color", text)
                                                }
                                            }
                                        }
                                    }

                                    // Font & Cỡ chữ
                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 8
                                        ColumnLayout {
                                            Layout.fillWidth: true; spacing: 3
                                            Text { text: "Font chính"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                                            StudioTextField {
                                                Layout.fillWidth: true; implicitHeight: 28; fontSize: 11
                                                text: (studio.extractedStyle.theme && studio.extractedStyle.theme.font_family) || ""
                                                placeholderText: "Be Vietnam Pro"
                                                onEditingFinished: studio.updateExtractedStyleField("font_family", text)
                                            }
                                        }
                                        ColumnLayout {
                                            Layout.preferredWidth: 74; spacing: 3
                                            Text { text: "Cỡ chữ"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                                            StudioTextField {
                                                Layout.fillWidth: true; implicitHeight: 28; monospace: true; fontSize: 11
                                                text: String((studio.extractedStyle.theme && studio.extractedStyle.theme.base_font_size) || 13)
                                                placeholderText: "13"
                                                onEditingFinished: studio.updateExtractedStyleField("base_font_size", text)
                                            }
                                        }
                                    }

                                    // Bo góc (px) dạng chọn nhanh gọn
                                    ColumnLayout {
                                        Layout.fillWidth: true; spacing: 3
                                        RowLayout {
                                            Layout.fillWidth: true
                                            Text { text: "Bo góc thẻ"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium; Layout.fillWidth: true }
                                            Text {
                                                text: String((studio.extractedStyle.theme && studio.extractedStyle.theme.corner_radius !== undefined) ? studio.extractedStyle.theme.corner_radius : 6) + " px"
                                                color: studio.palette.textMuted
                                                font.family: studio.monoFont; font.pixelSize: 10
                                            }
                                        }
                                        RowLayout {
                                            Layout.fillWidth: true; spacing: 4
                                            Repeater {
                                                model: [0, 4, 6, 10, 14]
                                                StudioChip {
                                                    Layout.fillWidth: true
                                                    property int curR: (studio.extractedStyle.theme && studio.extractedStyle.theme.corner_radius !== undefined) ? Number(studio.extractedStyle.theme.corner_radius) : 6
                                                    text: modelData === 0 ? "Vuông" : (modelData + "px")
                                                    monospace: modelData > 0
                                                    clickable: true
                                                    active: curR === modelData
                                                    implicitHeight: 24
                                                    onClicked: studio.updateExtractedStyleField("corner_radius", String(modelData))
                                                }
                                            }
                                        }
                                    }

                                    // Palette biểu đồ rút gọn
                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 6
                                        Text { text: "Palette biểu đồ"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10 }
                                        Row {
                                            spacing: 4
                                            Repeater {
                                                model: (studio.extractedStyle.theme && studio.extractedStyle.theme.chart_palette) ? studio.extractedStyle.theme.chart_palette.slice(0, 6) : []
                                                Rectangle {
                                                    width: 16; height: 12; radius: 3
                                                    color: String(modelData)
                                                    border.width: 1; border.color: studio.palette.border
                                                }
                                            }
                                        }
                                        Item { Layout.fillWidth: true }
                                        StudioButton {
                                            text: "Tự sửa WCAG"
                                            iconName: "shield"
                                            variant: "ghost"
                                            implicitHeight: 24; fontSize: 10; iconSize: 11; horizontalPadding: 7
                                            onClicked: studio.autoFixExtractedContrast()
                                        }
                                    }

                                    Item { Layout.fillHeight: true }

                                    // Nút hành động chính: Lưu vào thư viện + Áp dụng ngay
                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 6
                                        StudioButton {
                                            Layout.fillWidth: true
                                            text: "Lưu thư viện"
                                            iconName: "save"
                                            variant: "primary"
                                            implicitHeight: 32; fontSize: 11; iconSize: 13
                                            onClicked: studio.saveExtractedStyleAsTheme(themeNameField.text)
                                        }
                                        StudioButton {
                                            Layout.fillWidth: true
                                            text: "Áp dụng ngay"
                                            iconName: "check"
                                            variant: "accentSoft"
                                            implicitHeight: 32; fontSize: 11; iconSize: 13
                                            onClicked: {
                                                studio.updateExtractedStyleField("name", themeNameField.text)
                                                studio.applyExtractedStyle()
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // -------- KHỐI 2: THƯ VIỆN THEME TÙY CHỈNH (Lưu ngoài repo, CRUD + Xuất/Nhập JSON) --------
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 8
                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "THƯ VIỆN THEME TÙY CHỈNH (" + studio.customThemesList.length + ")"
                            color: studio.palette.textMuted
                            font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold; font.letterSpacing: 0.9
                            Layout.fillWidth: true
                        }
                        Text {
                            visible: studio.customThemesList.length === 0
                            text: "Lưu theme từ PPTX hoặc nhập theme.json để dùng cho mọi chế độ"
                            color: studio.palette.textMuted
                            font.family: studio.sansFont; font.pixelSize: 10
                        }
                    }

                    Flow {
                        visible: studio.customThemesList.length > 0
                        Layout.fillWidth: true
                        spacing: 10
                        Repeater {
                            model: studio.customThemesList
                            ColumnLayout {
                                width: Math.floor((stCol.width - 20) / 3)
                                spacing: 4
                                ThemePreviewCard {
                                    Layout.fillWidth: true
                                    themeData: modelData
                                    selected: studio.activeSlideTheme.id === modelData.id
                                    onClicked: studio.selectTheme(modelData.id)
                                }
                                RowLayout {
                                    Layout.fillWidth: true; spacing: 4
                                    StudioButton {
                                        Layout.fillWidth: true
                                        text: "Sửa"
                                        iconName: "edit"
                                        variant: "secondary"
                                        implicitHeight: 24; fontSize: 10; iconSize: 11; horizontalPadding: 6
                                        onClicked: { dlg.showBeforeTheme = false; studio.loadThemeForEditing(modelData.id) }
                                    }
                                    StudioButton {
                                        iconName: "copy"
                                        variant: "secondary"
                                        implicitWidth: 26; implicitHeight: 24; iconSize: 11
                                        tooltipText: "Nhân bản theme"
                                        onClicked: studio.duplicateThemeById(modelData.id)
                                    }
                                    StudioButton {
                                        iconName: "export"
                                        variant: "secondary"
                                        implicitWidth: 26; implicitHeight: 24; iconSize: 11
                                        tooltipText: "Xuất theme.json"
                                        onClicked: { dlg.exportThemeTargetId = modelData.id; exportThemeJsonDlg.open() }
                                    }
                                    StudioButton {
                                        iconName: "trash"
                                        variant: "danger"
                                        implicitWidth: 26; implicitHeight: 24; iconSize: 11
                                        tooltipText: "Xóa theme tùy chỉnh"
                                        onClicked: studio.deleteCustomThemeById(modelData.id)
                                    }
                                }
                            }
                        }
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

                // -------- KHỐI 3: 6 THEME CÔNG NGHIỆP CHUẨN WCAG --------
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 8
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "6 THEME CÔNG NGHIỆP CHUẨN WCAG"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold; font.letterSpacing: 0.9; Layout.fillWidth: true }
                        Text { text: "Bấm để áp dụng · Có thể nhân bản sang thư viện tùy chỉnh"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10 }
                    }
                    GridLayout {
                        Layout.fillWidth: true; columns: 3; columnSpacing: 10; rowSpacing: 10
                        Repeater {
                            model: studio.builtinThemesList
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 4
                                ThemePreviewCard {
                                    Layout.fillWidth: true
                                    themeData: modelData
                                    selected: studio.activeSlideTheme.id === modelData.id
                                    onClicked: studio.selectTheme(modelData.id)
                                }
                                RowLayout {
                                    Layout.fillWidth: true; spacing: 4
                                    Item { Layout.fillWidth: true }
                                    StudioButton {
                                        text: "Nhân bản"
                                        iconName: "copy"
                                        variant: "ghost"
                                        implicitHeight: 22; fontSize: 10; iconSize: 11; horizontalPadding: 7
                                        onClicked: studio.duplicateThemeById(modelData.id)
                                    }
                                }
                            }
                        }
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

                ColumnLayout {
                    Layout.fillWidth: true; spacing: 6
                    Text { text: "14 ARCHETYPE BỐ CỤC (BẤM ĐỂ THÊM SLIDE MẪU)"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold; font.letterSpacing: 0.9 }
                    GridLayout {
                        Layout.fillWidth: true; columns: 4; columnSpacing: 7; rowSpacing: 7
                        Repeater {
                            model: studio.archetypesList
                            Rectangle {
                                Layout.fillWidth: true; implicitHeight: 48; radius: DesignTokens.rMd
                                property bool isCurrent: studio.selectedSlide.layout === modelData.layout
                                color: isCurrent
                                       ? (archMa.containsMouse ? studio.palette.selectedHoverBg : studio.palette.selectedBg)
                                       : (archMa.containsMouse ? studio.palette.surfaceHover : studio.palette.surfaceRaised)
                                border.width: 1; border.color: isCurrent ? studio.palette.selectedBorder : studio.palette.border
                                Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

                                ColumnLayout {
                                    anchors.fill: parent; anchors.margins: 8; spacing: 3
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Text { text: modelData.label || ""; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.DemiBold; Layout.fillWidth: true; elide: Text.ElideRight }
                                        Text { text: modelData.layout || ""; color: studio.palette.accentFg; font.family: studio.monoFont; font.pixelSize: 9; font.weight: Font.DemiBold }
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: (modelData.variants || []).join(" · ")
                                        color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; elide: Text.ElideRight
                                    }
                                }
                                MouseArea {
                                    id: archMa
                                    anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        studio.addSlide(modelData.layout)
                                        dlg.close()
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // ==================== TAB 2: API, MODEL ROUTING & NGÂN SÁCH ====================
        Flickable {
            visible: dlg.activeSection === 2
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: width; contentHeight: apiCol.implicitHeight + 28; clip: true
            ScrollBar.vertical: StudioScrollBar {}

            ColumnLayout {
                id: apiCol; width: parent.width - 28; x: 14; y: 14; spacing: 14

                ColumnLayout {
                    Layout.fillWidth: true; spacing: 8
                    Text { text: "Kết nối OpenAI-Compatible & Model Routing"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold }
                    GridLayout {
                        Layout.fillWidth: true; columns: 2; columnSpacing: 12; rowSpacing: 8
                        Text { text: "Base URL"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                        Text { text: "API Key (lưu ngoài repo, chmod 600)"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }

                        StudioTextField { id: baseUrlIn; Layout.fillWidth: true; monospace: true; fontSize: 11; text: studio.appConfig.base_url || "" }
                        StudioTextField {
                            id: keyIn; Layout.fillWidth: true; fontSize: 11; echoMode: TextInput.Password
                            placeholderText: studio.appConfig.has_api_key ? studio.appConfig.api_key_masked : "sk-..."
                        }

                        Text { text: "Model chính (mặc định: qwen3.8-flash)"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                        Text { text: "Model phụ giá rẻ (tùy chọn — routing)"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }

                        StudioTextField { id: modelIn; Layout.fillWidth: true; monospace: true; fontSize: 11; text: studio.appConfig.model || "qwen3.8-flash" }
                        StudioTextField { id: cheapModelIn; Layout.fillWidth: true; monospace: true; fontSize: 11; text: studio.appConfig.cheap_model || ""; placeholderText: "VD: qwen-turbo (trống = model chính)" }
                    }

                    RowLayout {
                        Layout.fillWidth: true; spacing: 8; Layout.topMargin: 4
                        StudioButton {
                            text: "Lưu cấu hình API"; iconName: "save"; variant: "primary"
                            implicitHeight: 32; fontSize: 12
                            onClicked: studio.saveApiConfigEx(baseUrlIn.text, keyIn.text, modelIn.text, cheapModelIn.text, studio.appConfig.temperature || 0.25, studio.appConfig.max_tokens || 4096)
                        }
                        StudioButton {
                            text: "Test kết nối"; iconName: "refresh"; variant: "secondary"
                            implicitHeight: 32; fontSize: 11
                            onClicked: studio.testApiConnection()
                        }
                        StudioButton {
                            text: "Tải danh sách model"; variant: "secondary"
                            implicitHeight: 32; fontSize: 11
                            onClicked: studio.fetchModels()
                        }
                        Item { Layout.fillWidth: true }
                        Text { text: studio.connectionStatus; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 11 }
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

                ColumnLayout {
                    Layout.fillWidth: true; spacing: 8
                    Text { text: "Ngân sách Token (Chống vượt trần ngoài ý muốn)"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 8
                        StudioTextField {
                            id: budgetCapIn; Layout.fillWidth: true; monospace: true; fontSize: 11
                            text: String(studio.budgetConfig.total_budget_tokens || 0)
                            placeholderText: "Trần tổng token (0 = không giới hạn)"
                        }
                        StudioButton {
                            text: "Lưu ngân sách"; variant: "secondary"; implicitHeight: 34; fontSize: 11
                            onClicked: studio.saveBudgetConfig(JSON.stringify({ total_budget_tokens: parseInt(budgetCapIn.text) || 0, max_output_tokens: studio.appConfig.max_tokens || 4096 }))
                        }
                    }
                }
            }
        }

        // ==================== TAB 3: GLOSSARY, DIFF ACCEPT/REJECT ====================
        RowLayout {
            visible: dlg.activeSection === 3
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.margins: 14; spacing: 14

            ColumnLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 8
                Text { text: "Ngôn ngữ nguồn / đích (VD: auto, vi, en, ja, zh)"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 12; font.weight: Font.DemiBold }
                RowLayout {
                    Layout.fillWidth: true; spacing: 6
                    StudioTextField { id: srcLangIn; Layout.fillWidth: true; implicitHeight: 30; monospace: true; fontSize: 11; text: (studio.currentProject.report_meta && studio.currentProject.report_meta.translate_source_lang) || "auto"; placeholderText: "auto / vi" }
                    StudioTextField { id: tgtLangIn; Layout.fillWidth: true; implicitHeight: 30; monospace: true; fontSize: 11; text: (studio.currentProject.report_meta && studio.currentProject.report_meta.translate_target_lang) || "en"; placeholderText: "en / vi / ja" }
                    StudioButton { text: "Áp mã"; variant: "secondary"; implicitHeight: 30; fontSize: 11; onClicked: studio.setTranslateLanguages(srcLangIn.text, tgtLangIn.text) }
                }

                Text { text: "Glossary Dịch (mỗi dòng: Thuật ngữ gốc = Bản dịch)"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                Rectangle {
                    Layout.fillWidth: true; Layout.preferredHeight: 115; radius: DesignTokens.rMd
                    color: studio.palette.bg; border.width: 1; border.color: studio.palette.border
                    TextArea {
                        id: glossaryArea; anchors.fill: parent; padding: 8
                        placeholderText: "Phế phẩm = Scrap\nDừng máy ngoài kế hoạch = Unplanned Downtime"
                        color: studio.palette.text; placeholderTextColor: studio.palette.textMuted
                        font.family: studio.monoFont; font.pixelSize: 11; wrapMode: TextArea.Wrap; background: Item {}
                    }
                }

                Text { text: "Danh sách KHÔNG DỊCH (mỗi dòng 1 cụm)"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                Rectangle {
                    Layout.fillWidth: true; Layout.preferredHeight: 84; radius: DesignTokens.rMd
                    color: studio.palette.bg; border.width: 1; border.color: studio.palette.border
                    TextArea {
                        id: dntArea; anchors.fill: parent; padding: 8
                        placeholderText: "OEE\nCNC-04\nCAPA"
                        color: studio.palette.text; placeholderTextColor: studio.palette.textMuted
                        font.family: studio.monoFont; font.pixelSize: 11; wrapMode: TextArea.Wrap; background: Item {}
                    }
                }

                StudioButton {
                    text: "Lưu Glossary & Không dịch"; iconName: "save"; variant: "primary"
                    implicitHeight: 32; fontSize: 11
                    onClicked: studio.saveGlossaryConfig(glossaryArea.text, dntArea.text, true)
                }
                Item { Layout.fillHeight: true }
            }

            Rectangle { Layout.fillHeight: true; width: 1; color: studio.palette.borderSubtle }

            ColumnLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 8
                RowLayout {
                    Layout.fillWidth: true; spacing: 6
                    Text { text: "Diff từng slide (Accept / Reject)"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 12; font.weight: Font.DemiBold; Layout.fillWidth: true }
                    StudioButton { text: "Chấp nhận hết"; variant: "success"; implicitHeight: 26; fontSize: 10; horizontalPadding: 8; onClicked: studio.decideAllSlideDiffs("accept") }
                    StudioButton { text: "Giữ bản cũ"; variant: "secondary"; implicitHeight: 26; fontSize: 10; horizontalPadding: 8; onClicked: studio.decideAllSlideDiffs("reject") }
                }

                ListView {
                    Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 5
                    model: studio.liveDiff
                    ScrollBar.vertical: StudioScrollBar {}
                    delegate: Rectangle {
                        width: ListView.view.width; height: 38; radius: DesignTokens.rSm
                        color: studio.palette.surfaceRaised; border.width: 1; border.color: studio.palette.border
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 8; spacing: 6
                            Text { Layout.fillWidth: true; text: modelData.summary || ""; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 11; elide: Text.ElideRight }
                            StudioButton {
                                text: "Accept"; implicitHeight: 24; fontSize: 10; horizontalPadding: 8
                                variant: studio.diffDecisions[String(modelData.slide_index)] !== "reject" ? "success" : "secondary"
                                onClicked: studio.setSlideDiffDecision(modelData.slide_index, "accept")
                            }
                            StudioButton {
                                text: "Reject"; implicitHeight: 24; fontSize: 10; horizontalPadding: 8
                                variant: studio.diffDecisions[String(modelData.slide_index)] === "reject" ? "danger" : "secondary"
                                onClicked: studio.setSlideDiffDecision(modelData.slide_index, "reject")
                            }
                        }
                    }
                }
            }
        }
    }
}
