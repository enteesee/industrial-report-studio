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
    property string lastSyncedBaseUrl: ""
    property string lastSyncedModel: ""
    property string lastSyncedContextWindow: "250000"
    property string lastSyncedReasoningEffort: "medium"
    property string lastSyncedProxyMode: "system"
    property string lastSyncedProxyUrl: ""
    property string lastSyncedNoProxy: ""
    property string lastSyncedCaBundle: ""
    property bool lastSyncedVerifySsl: true
    property string proxyModeSelected: "system"
    property string reasoningEffortSelected: "medium"
    property bool verifySslEnabled: true

    function reasoningEffortToIndex(effort) {
        var e = String(effort || "medium").toLowerCase()
        if (e === "low") return 0
        if (e === "high") return 2
        return 1
    }

    function indexToReasoningEffort(idx) {
        if (idx === 0) return "low"
        if (idx === 2) return "high"
        return "medium"
    }

    function proxyModeToIndex(mode) {
        var m = String(mode || "system").toLowerCase()
        if (m === "manual") return 1
        if (m === "off") return 2
        return 0
    }

    function indexToProxyMode(idx) {
        if (idx === 1) return "manual"
        if (idx === 2) return "off"
        return "system"
    }

    function buildApiPayloadJson() {
        return JSON.stringify({
            base_url: baseUrlIn.text,
            api_key: keyIn.text,
            model: modelIn.text,
            cheap_model: cheapModelIn.text,
            temperature: studio.appConfig.temperature || 0.25,
            max_tokens: parseInt(maxTokensIn.text) || studio.appConfig.max_tokens || 8192,
            context_window: parseInt(contextWindowIn.text) || studio.appConfig.context_window || 250000,
            reasoning_effort: dlg.reasoningEffortSelected,
            proxy_mode: dlg.proxyModeSelected,
            proxy_url: proxyUrlIn.text,
            no_proxy: noProxyIn.text,
            ca_bundle_path: caBundleIn.text,
            verify_ssl: dlg.verifySslEnabled,
            extra_headers_json: extraHeadersIn.text
        })
    }

    function syncApiFieldsFromConfig(force) {
        var cfg = studio.appConfig || ({})
        var cfgBase = cfg.base_url || ""
        var cfgModel = cfg.model || ""
        var cfgContextWindow = String(cfg.context_window || 250000)
        var cfgReasoningEffort = String(cfg.reasoning_effort || "medium").toLowerCase()
        var cfgProxyMode = cfg.proxy_mode || "system"
        var cfgProxyUrl = cfg.proxy_url || ""
        var cfgNoProxy = cfg.no_proxy || ""
        var cfgCa = cfg.ca_bundle_path || ""
        var cfgVerify = (cfg.verify_ssl === undefined) ? true : Boolean(cfg.verify_ssl)

        if (force || cfgBase !== dlg.lastSyncedBaseUrl) {
            baseUrlIn.text = cfgBase
            dlg.lastSyncedBaseUrl = cfgBase
        }
        if (force || cfgModel !== dlg.lastSyncedModel) {
            modelIn.text = cfgModel || "qwen3.8-flash"
            dlg.lastSyncedModel = cfgModel
        }
        if (force || cfgContextWindow !== dlg.lastSyncedContextWindow) {
            contextWindowIn.text = cfgContextWindow
            dlg.lastSyncedContextWindow = cfgContextWindow
        }
        if (force || cfgReasoningEffort !== dlg.lastSyncedReasoningEffort) {
            dlg.reasoningEffortSelected = cfgReasoningEffort
            dlg.lastSyncedReasoningEffort = cfgReasoningEffort
        }
        if (force || cfgProxyMode !== dlg.lastSyncedProxyMode) {
            dlg.proxyModeSelected = cfgProxyMode
            dlg.lastSyncedProxyMode = cfgProxyMode
        }
        if (force || cfgProxyUrl !== dlg.lastSyncedProxyUrl) {
            proxyUrlIn.text = cfgProxyUrl
            dlg.lastSyncedProxyUrl = cfgProxyUrl
        }
        if (force || cfgNoProxy !== dlg.lastSyncedNoProxy) {
            noProxyIn.text = cfgNoProxy
            dlg.lastSyncedNoProxy = cfgNoProxy
        }
        if (force || cfgCa !== dlg.lastSyncedCaBundle) {
            caBundleIn.text = cfgCa
            dlg.lastSyncedCaBundle = cfgCa
        }
        if (force || cfgVerify !== dlg.lastSyncedVerifySsl) {
            dlg.verifySslEnabled = cfgVerify
            dlg.lastSyncedVerifySsl = cfgVerify
        }
        if (cfg.has_api_key && !keyIn.inputFocused) {
            keyIn.text = ""
        }
        if (cfg.has_extra_headers && !extraHeadersIn.inputFocused) {
            extraHeadersIn.text = ""
        }
    }

    function findPresetIndex(rawUrl) {
        var norm = String(rawUrl || "").trim().replace(/\/+$/, "").toLowerCase()
        var presets = studio.apiProviderPresets || []
        var customIdx = Math.max(0, presets.length - 1)
        for (var i = 0; i < presets.length; i++) {
            var pUrl = String(presets[i].base_url || "").trim().replace(/\/+$/, "").toLowerCase()
            if (pUrl.length > 0 && pUrl === norm) return i
            if (presets[i].id === "custom") customIdx = i
        }
        return customIdx
    }

    function findModelIndex(modelName) {
        var target = String(modelName || "").trim()
        var list = studio.availableModels || []
        for (var i = 0; i < list.length; i++) {
            if (String(list[i]) === target) return i
        }
        return -1
    }

    Connections {
        target: studio
        function onConfigChanged() {
            dlg.syncApiFieldsFromConfig(false)
        }
    }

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
        dlg.syncApiFieldsFromConfig(true)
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

    FileDialog {
        id: caBundleFileDlg
        title: "Chọn file chứng chỉ CA nội bộ (.pem / .crt)"
        fileMode: FileDialog.OpenFile
        nameFilters: ["Chứng chỉ CA (*.pem *.crt *.cer)", "Tất cả tệp (*)"]
        onAccepted: {
            var localPath = studio.normalizeLocalFilePath(String(selectedFile))
            if (localPath && localPath.length > 0) {
                caBundleIn.text = localPath
            }
        }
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

                // -------- KHỐI 3: 6 THEME DOANH NGHIỆP & CÔNG NGHIỆP CHUẨN WCAG AA --------
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 8
                    RowLayout {
                        Layout.fillWidth: true
                        Text { text: "6 THEME DOANH NGHIỆP & CÔNG NGHIỆP CHUẨN WCAG AA"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold; font.letterSpacing: 0.9; Layout.fillWidth: true }
                        Text { text: "5 nền sáng in/chiếu + 1 tối phòng họp · Bấm để áp dụng"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10 }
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

        // ==================== TAB 2: API, PRESET REGION, CHẨN ĐOÁN & NGÂN SÁCH ====================
        Flickable {
            visible: dlg.activeSection === 2
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: width; contentHeight: apiCol.implicitHeight + 28; clip: true
            ScrollBar.vertical: StudioScrollBar {}

            ColumnLayout {
                id: apiCol; width: parent.width - 28; x: 14; y: 12; spacing: 10

                // Banner cam kết riêng tư cục bộ (không telemetry, chỉ gọi Base URL người dùng nhập)
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: privacyRow.implicitHeight + 16
                    radius: DesignTokens.rMd
                    color: studio.palette.ragGreenSoft
                    border.width: 1
                    border.color: DesignTokens.withAlpha(studio.palette.ragGreen, 0.45)

                    RowLayout {
                        id: privacyRow
                        anchors.fill: parent
                        anchors.margins: 8
                        spacing: 9

                        IconGlyph {
                            Layout.alignment: Qt.AlignTop
                            Layout.topMargin: 2
                            name: "shield"
                            width: 16; height: 16
                            strokeColor: studio.palette.ragGreen
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            Text {
                                Layout.fillWidth: true
                                text: studio.privacyNotice
                                color: studio.palette.text
                                font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.DemiBold
                                wrapMode: Text.Wrap
                                lineHeight: 1.25
                            }
                            Text {
                                Layout.fillWidth: true
                                text: "API key, mật khẩu proxy & header phụ chỉ lưu cục bộ ngoài repo (chmod 600): " + (studio.appConfig.config_path || "~/.industrial-report-studio/config.json")
                                color: studio.palette.textSecondary
                                font.family: studio.monoFont; font.pixelSize: 10
                                elide: Text.ElideMiddle
                            }
                        }
                    }
                }

                // Khối kết nối OpenAI-Compatible kiểu Cline (Preset Region + Base URL + API Key + Tải model ngay)
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: apiConnCol.implicitHeight + 20
                    radius: DesignTokens.rLg
                    color: studio.palette.surfaceRaised
                    border.width: 1
                    border.color: studio.palette.border

                    ColumnLayout {
                        id: apiConnCol
                        anchors.fill: parent
                        anchors.margins: 10
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Text {
                                text: "Kết nối API OpenAI-Compatible & Chọn Region"
                                color: studio.palette.text
                                font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold
                                Layout.fillWidth: true
                            }
                            StudioChip {
                                text: studio.connectionStatus
                                monospace: true
                                implicitHeight: 22
                                tone: {
                                    if (studio.apiDiagnostic.length > 0) return "red"
                                    var st = String(studio.connectionStatus || "")
                                    if (st.indexOf("Đã kết nối") === 0 || st.indexOf("Đã tải") === 0) return "green"
                                    return "neutral"
                                }
                            }
                        }

                        // Chọn nhanh nhà cung cấp / Region
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4

                            Text {
                                text: "Nhà cung cấp / Region (chọn nhanh Base URL — không ghi đè API key hay Model)"
                                color: studio.palette.textSecondary
                                font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                StudioDropdown {
                                    id: providerPresetDropdown
                                    objectName: "apiProviderPresetDropdown"
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 420
                                    popupMinWidth: 420
                                    model: studio.apiProviderPresets
                                    textRole: "label"
                                    subtitleRole: "region"
                                    currentIndex: dlg.findPresetIndex(baseUrlIn.text)
                                    onActivated: function(idx) {
                                        var presets = studio.apiProviderPresets || []
                                        var picked = presets[idx]
                                        if (picked && picked.base_url && picked.base_url.length > 0) {
                                            baseUrlIn.text = picked.base_url
                                        }
                                    }
                                }

                                StudioChip {
                                    text: {
                                        var presets = studio.apiProviderPresets || []
                                        var p = presets[dlg.findPresetIndex(baseUrlIn.text)]
                                        return (p && p.region) ? ("Region: " + p.region) : "Region: Custom"
                                    }
                                    tone: "accent"
                                    monospace: true
                                    implicitHeight: 28
                                }
                            }

                            // Lưu ý Gateway nội bộ & Region DashScope rõ ràng
                            Text {
                                Layout.fillWidth: true
                                text: "Gateway nội bộ công ty: chọn 'Tùy chỉnh (Gateway nội bộ / Tự host)' rồi dán Base URL nội bộ (vd https://ai-gateway.corp.local/v1). Với Qwen DashScope công cộng: API key gắn cố định theo region (Bắc Kinh / Singapore / Mỹ / Hồng Kông)."
                                color: studio.palette.textMuted
                                font.family: studio.sansFont; font.pixelSize: 10
                                wrapMode: Text.Wrap
                                lineHeight: 1.3
                            }
                        }

                        // Base URL + API Key
                        GridLayout {
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: 12
                            rowSpacing: 6

                            Text { text: "Base URL (tự chuẩn hóa /v1, tự cắt /chat/completions nếu dán nhầm)"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                            RowLayout {
                                Layout.fillWidth: true
                                Text { text: "API Key"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium; Layout.fillWidth: true }
                                Text {
                                    visible: Boolean(studio.appConfig.has_api_key)
                                    text: "Đã lưu (" + (studio.appConfig.api_key_source === "env" ? "biến môi trường" : "cục bộ") + ")"
                                    color: studio.palette.ragGreen
                                    font.family: studio.monoFont; font.pixelSize: 10
                                }
                            }

                            StudioTextField {
                                id: baseUrlIn
                                objectName: "apiBaseUrlField"
                                Layout.fillWidth: true
                                monospace: true; fontSize: 11
                                text: studio.appConfig.base_url || ""
                                placeholderText: "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                StudioTextField {
                                    id: keyIn
                                    objectName: "apiKeyField"
                                    Layout.fillWidth: true
                                    fontSize: 11
                                    echoMode: TextInput.Password
                                    placeholderText: studio.appConfig.has_api_key ? (studio.appConfig.api_key_masked + " (để trống = dùng key đã lưu)") : "sk-..."
                                }
                                StudioButton {
                                    visible: Boolean(studio.appConfig.has_api_key)
                                    text: "Xóa key"
                                    variant: "ghost"
                                    implicitHeight: 34; fontSize: 10; horizontalPadding: 8
                                    onClicked: { keyIn.text = ""; studio.clearApiKey() }
                                }
                            }
                        }

                        // Thanh hành động kiểu Cline: Tải danh sách model / Test kết nối ngay từ field đang gõ (tự lưu khi thành công)
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Layout.topMargin: 2

                            StudioButton {
                                objectName: "fetchModelsBtn"
                                text: studio.isApiBusy ? "Đang tải..." : "Tải danh sách model"
                                iconName: "refresh"
                                variant: "primary"
                                enabled: !studio.isApiBusy
                                implicitHeight: 32; fontSize: 11; iconSize: 12; horizontalPadding: 12
                                onClicked: studio.fetchModelsWithConfig(dlg.buildApiPayloadJson())
                            }
                            StudioButton {
                                objectName: "testApiConnectionBtn"
                                text: "Test kết nối"
                                iconName: "ok"
                                variant: "secondary"
                                enabled: !studio.isApiBusy
                                implicitHeight: 32; fontSize: 11; iconSize: 12; horizontalPadding: 11
                                onClicked: studio.testApiConnectionWithConfig(dlg.buildApiPayloadJson())
                            }
                            StudioButton {
                                objectName: "saveApiConfigBtn"
                                text: "Lưu cấu hình"
                                iconName: "save"
                                variant: "secondary"
                                enabled: !studio.isApiBusy
                                implicitHeight: 32; fontSize: 11; iconSize: 12; horizontalPadding: 11
                                onClicked: studio.saveFullApiConfig(dlg.buildApiPayloadJson())
                            }
                            Item { Layout.fillWidth: true }
                            Text {
                                text: "Tự áp Proxy / CA / Header đang gõ & tự lưu khi kết nối thành công"
                                color: studio.palette.textMuted
                                font.family: studio.sansFont; font.pixelSize: 10
                            }
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

                        // Chọn Model từ danh sách vừa tải + nhập tay + Model phụ giá rẻ
                        GridLayout {
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: 12
                            rowSpacing: 6

                            Text {
                                text: "Model chính (" + (studio.availableModels ? studio.availableModels.length : 0) + " model trong danh sách)"
                                color: studio.palette.textSecondary
                                font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                            }
                            Text {
                                text: "Model phụ giá rẻ (tùy chọn — routing)"
                                color: studio.palette.textSecondary
                                font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                StudioDropdown {
                                    id: loadedModelsDropdown
                                    objectName: "apiLoadedModelsDropdown"
                                    Layout.preferredWidth: 210
                                    compact: true
                                    popupMinWidth: 260
                                    model: studio.availableModels
                                    currentIndex: Math.max(0, dlg.findModelIndex(modelIn.text))
                                    onActivated: function(idx) {
                                        var list = studio.availableModels || []
                                        if (idx >= 0 && idx < list.length) {
                                            modelIn.text = String(list[idx])
                                            studio.saveFullApiConfig(dlg.buildApiPayloadJson())
                                        }
                                    }
                                }
                                StudioTextField {
                                    id: modelIn
                                    objectName: "apiModelField"
                                    Layout.fillWidth: true
                                    implicitHeight: 30
                                    monospace: true; fontSize: 11
                                    text: studio.appConfig.model || "qwen3.8-flash"
                                    placeholderText: "VD: qwen3.8-flash"
                                }
                            }

                            StudioTextField {
                                id: cheapModelIn
                                Layout.fillWidth: true
                                implicitHeight: 30
                                monospace: true; fontSize: 11
                                text: studio.appConfig.cheap_model || ""
                                placeholderText: "VD: qwen-turbo (trống = dùng model chính)"
                            }

                            Text {
                                text: "Context Window (token · mặc định 250000 — ngưỡng cảnh báo cục bộ)"
                                color: studio.palette.textSecondary
                                font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                            }
                            Text {
                                text: "Reasoning Effort (mặc định medium — tự bỏ nếu provider không hỗ trợ)"
                                color: studio.palette.textSecondary
                                font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                            }

                            StudioTextField {
                                id: contextWindowIn
                                objectName: "apiContextWindowField"
                                Layout.fillWidth: true
                                implicitHeight: 30
                                monospace: true; fontSize: 11
                                text: String(studio.appConfig.context_window || 250000)
                                placeholderText: "250000"
                            }

                            StudioSegmented {
                                id: reasoningEffortSegmented
                                objectName: "apiReasoningEffortSegmented"
                                Layout.fillWidth: true
                                compact: true
                                items: ["low", "medium", "high"]
                                currentIndex: dlg.reasoningEffortToIndex(dlg.reasoningEffortSelected)
                                onActivated: function(idx) {
                                    dlg.reasoningEffortSelected = dlg.indexToReasoningEffort(idx)
                                }
                            }
                        }
                    }
                }

                // Khối Mạng công ty: Proxy hệ thống/thủ công/tắt, Chứng chỉ CA nội bộ, SSL & Header phụ
                Rectangle {
                    id: apiNetworkCard
                    objectName: "apiNetworkCard"
                    Layout.fillWidth: true
                    implicitHeight: apiNetCol.implicitHeight + 20
                    radius: DesignTokens.rLg
                    color: studio.palette.surfaceRaised
                    border.width: 1
                    border.color: studio.palette.border

                    ColumnLayout {
                        id: apiNetCol
                        anchors.fill: parent
                        anchors.margins: 10
                        spacing: 9

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            IconGlyph {
                                name: "globe"
                                width: 15; height: 15
                                strokeColor: studio.palette.accentFg
                            }
                            Text {
                                text: "Mạng công ty — Proxy, Chứng chỉ CA nội bộ & Header phụ"
                                color: studio.palette.text
                                font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold
                                Layout.fillWidth: true
                            }
                            StudioChip {
                                text: dlg.proxyModeSelected === "system"
                                      ? "Proxy: Hệ thống"
                                      : (dlg.proxyModeSelected === "manual" ? "Proxy: Thủ công" : "Proxy: Đi thẳng")
                                monospace: true
                                tone: dlg.proxyModeSelected === "off" ? "neutral" : "accent"
                                implicitHeight: 22
                            }
                            StudioChip {
                                text: !dlg.verifySslEnabled
                                      ? "SSL: TẮT XÁC MINH"
                                      : (caBundleIn.text.trim().length > 0 ? "SSL: CA nội bộ" : "SSL: Mặc định")
                                monospace: true
                                tone: !dlg.verifySslEnabled ? "red" : (caBundleIn.text.trim().length > 0 ? "green" : "neutral")
                                implicitHeight: 22
                            }
                        }

                        // 1. Chế độ Proxy + URL Proxy thủ công + NO_PROXY
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 10

                                Text {
                                    text: "Chế độ Proxy"
                                    color: studio.palette.textSecondary
                                    font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                                }

                                StudioSegmented {
                                    id: proxyModeSegmented
                                    objectName: "apiProxyModeSegmented"
                                    compact: true
                                    items: ["Hệ thống (tự động)", "Thủ công", "Tắt (đi thẳng)"]
                                    currentIndex: dlg.proxyModeToIndex(dlg.proxyModeSelected)
                                    onActivated: function(idx) {
                                        dlg.proxyModeSelected = dlg.indexToProxyMode(idx)
                                    }
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: dlg.proxyModeSelected === "system"
                                          ? "Đọc proxy Windows Registry / macOS scutil / biến môi trường Linux; tôn trọng NO_PROXY."
                                          : (dlg.proxyModeSelected === "manual"
                                             ? "Chỉ dùng proxy cho Base URL bạn nhập; tôn trọng NO_PROXY."
                                             : "Kết nối trực tiếp tới Base URL, bỏ qua mọi proxy hệ thống/môi trường.")
                                    color: studio.palette.textMuted
                                    font.family: studio.sansFont; font.pixelSize: 10
                                    elide: Text.ElideRight
                                }
                            }

                            GridLayout {
                                visible: dlg.proxyModeSelected !== "off"
                                Layout.fillWidth: true
                                columns: dlg.proxyModeSelected === "manual" ? 2 : 1
                                columnSpacing: 12
                                rowSpacing: 4

                                RowLayout {
                                    visible: dlg.proxyModeSelected === "manual"
                                    Layout.fillWidth: true
                                    Text {
                                        text: "URL Proxy thủ công (có thể kèm user:pass)"
                                        color: studio.palette.textSecondary
                                        font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                                        Layout.fillWidth: true
                                    }
                                    Text {
                                        visible: Boolean(studio.appConfig.has_proxy_password)
                                        text: "Đã che mật khẩu"
                                        color: studio.palette.ragGreen
                                        font.family: studio.monoFont; font.pixelSize: 10
                                    }
                                }

                                Text {
                                    text: "NO_PROXY bổ sung (bỏ qua proxy cho host nội bộ, hỗ trợ *.domain, hậu tố domain)"
                                    color: studio.palette.textSecondary
                                    font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                                }

                                StudioTextField {
                                    id: proxyUrlIn
                                    objectName: "apiProxyUrlField"
                                    visible: dlg.proxyModeSelected === "manual"
                                    Layout.fillWidth: true
                                    implicitHeight: 30
                                    monospace: true; fontSize: 11
                                    text: studio.appConfig.proxy_url || ""
                                    placeholderText: "http://proxy.corp.local:8080 hoặc http://user:pass@proxy.corp.local:8080"
                                }

                                StudioTextField {
                                    id: noProxyIn
                                    objectName: "apiNoProxyField"
                                    Layout.fillWidth: true
                                    implicitHeight: 30
                                    monospace: true; fontSize: 11
                                    text: studio.appConfig.no_proxy || ""
                                    placeholderText: "VD: localhost,127.0.0.1,*.corp.local,ai-gateway.internal"
                                }
                            }
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

                        // 2. Chứng chỉ CA nội bộ & Tùy chọn tắt xác minh SSL (kèm cảnh báo đỏ)
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            Text {
                                text: "Chứng chỉ CA nội bộ (.pem / .crt — dùng khi gateway/proxy công ty ký bằng Root CA riêng)"
                                color: studio.palette.textSecondary
                                font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6

                                StudioTextField {
                                    id: caBundleIn
                                    objectName: "apiCaBundleField"
                                    Layout.fillWidth: true
                                    implicitHeight: 30
                                    monospace: true; fontSize: 11
                                    text: studio.appConfig.ca_bundle_path || ""
                                    placeholderText: "Trống = dùng kho chứng chỉ mặc định của httpx (vd: C:\\certs\\corp-root-ca.pem)"
                                }
                                StudioButton {
                                    objectName: "browseCaBundleBtn"
                                    text: "Chọn file CA"
                                    iconName: "folder"
                                    variant: "secondary"
                                    implicitHeight: 30; fontSize: 11; iconSize: 12; horizontalPadding: 10
                                    onClicked: caBundleFileDlg.open()
                                }
                                StudioButton {
                                    visible: caBundleIn.text.trim().length > 0
                                    text: "Xóa"
                                    variant: "ghost"
                                    implicitHeight: 30; fontSize: 10; horizontalPadding: 8
                                    onClicked: caBundleIn.text = ""
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Layout.topMargin: 2

                                StudioSwitch {
                                    id: disableSslSwitch
                                    objectName: "apiDisableSslSwitch"
                                    checked: !dlg.verifySslEnabled
                                    onToggled: function(isDisabled) {
                                        dlg.verifySslEnabled = !isDisabled
                                    }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: "Tắt xác minh chứng chỉ SSL (mặc định BẬT xác minh — chỉ bật tùy chọn này khi thật sự cần chẩn đoán)"
                                    color: !dlg.verifySslEnabled ? studio.palette.ragRed : studio.palette.textSecondary
                                    font.family: studio.sansFont; font.pixelSize: 11
                                    font.weight: !dlg.verifySslEnabled ? Font.DemiBold : Font.Normal
                                    wrapMode: Text.Wrap
                                }
                            }

                            // Cảnh báo đỏ rõ rủi ro khi user chủ động tắt xác minh SSL
                            Rectangle {
                                id: sslDangerWarningBox
                                objectName: "apiSslDangerWarning"
                                visible: !dlg.verifySslEnabled
                                Layout.fillWidth: true
                                implicitHeight: sslWarnText.implicitHeight + 14
                                radius: DesignTokens.rSm
                                color: studio.palette.ragRedSoft
                                border.width: 1
                                border.color: studio.palette.ragRed

                                Text {
                                    id: sslWarnText
                                    anchors.fill: parent
                                    anchors.margins: 7
                                    text: "CẢNH BÁO RỦI RO BẢO MẬT: Đang tắt xác minh SSL (verify_ssl = false). Mọi kết nối tới Base URL sẽ bỏ qua kiểm tra chứng chỉ TLS và có nguy cơ bị chặn nghe lén (MITM). Khuyến nghị tắt tùy chọn này và chọn file Chứng chỉ CA nội bộ (.pem/.crt) ở trên."
                                    color: studio.palette.ragRed
                                    font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold
                                    wrapMode: Text.Wrap
                                    lineHeight: 1.25
                                }
                            }
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

                        // 3. Header phụ nhà cung cấp / Gateway (JSON object string -> string)
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 5

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                Text {
                                    text: "Header phụ gửi kèm mọi request (JSON tùy chọn — cấm ghi đè Authorization / Host / Content-Length)"
                                    color: studio.palette.textSecondary
                                    font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                                    Layout.fillWidth: true
                                    elide: Text.ElideRight
                                }
                                Text {
                                    visible: Boolean(studio.appConfig.has_extra_headers)
                                    text: "Đã lưu " + (studio.appConfig.extra_headers_count || 0) + " header: " + ((studio.appConfig.extra_header_keys || []).join(", "))
                                    color: studio.palette.ragGreen
                                    font.family: studio.monoFont; font.pixelSize: 10
                                }
                                StudioButton {
                                    visible: Boolean(studio.appConfig.has_extra_headers)
                                    text: "Xóa headers"
                                    variant: "ghost"
                                    implicitHeight: 24; fontSize: 10; horizontalPadding: 7
                                    onClicked: { extraHeadersIn.text = ""; studio.clearExtraHeaders() }
                                }
                            }

                            StudioTextField {
                                id: extraHeadersIn
                                objectName: "apiExtraHeadersField"
                                Layout.fillWidth: true
                                implicitHeight: 30
                                monospace: true; fontSize: 11
                                placeholderText: studio.appConfig.has_extra_headers
                                                 ? "Đã lưu header phụ (để trống = giữ nguyên; nhập {} để xóa; nhập JSON mới để thay thế)"
                                                 : 'VD: {"X-Api-Version": "2024-10", "X-Tenant-Id": "factory-01"}'
                            }

                            Text {
                                Layout.fillWidth: true
                                text: "Giá trị header phụ được coi là thông tin nhạy cảm: lưu cục bộ chmod 600 và không bao giờ hiện trong chẩn đoán hay log."
                                color: studio.palette.textMuted
                                font.family: studio.sansFont; font.pixelSize: 10
                                wrapMode: Text.Wrap
                            }
                        }
                    }
                }

                // Khối Chẩn đoán lỗi API chi tiết (chỉ hiện khi có lỗi, đã scrub sạch API key)
                Rectangle {
                    id: apiDiagCard
                    objectName: "apiDiagnosticCard"
                    visible: studio.apiDiagnostic.length > 0
                    Layout.fillWidth: true
                    implicitHeight: diagCol.implicitHeight + 20
                    radius: DesignTokens.rLg
                    color: studio.palette.ragRedSoft
                    border.width: 1
                    border.color: DesignTokens.withAlpha(studio.palette.ragRed, 0.65)

                    ColumnLayout {
                        id: diagCol
                        anchors.fill: parent
                        anchors.margins: 10
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            StudioChip {
                                text: (studio.apiLastError && studio.apiLastError.code) ? String(studio.apiLastError.code) : "API_ERROR"
                                tone: "red"
                                monospace: true
                                implicitHeight: 22
                            }

                            Text {
                                Layout.fillWidth: true
                                text: (studio.apiLastError && studio.apiLastError.url)
                                      ? ("URL gọi: " + String(studio.apiLastError.url))
                                      : "Chẩn đoán lỗi kết nối API (đã ẩn API key)"
                                color: studio.palette.text
                                font.family: studio.monoFont; font.pixelSize: 10; font.weight: Font.Medium
                                elide: Text.ElideMiddle
                            }

                            StudioButton {
                                objectName: "copyApiDiagnosticBtn"
                                text: "Sao chép chẩn đoán"
                                iconName: "copy"
                                variant: "secondary"
                                tooltipText: "Đã ẩn toàn bộ API key, mật khẩu proxy và giá trị header phụ"
                                implicitHeight: 26; fontSize: 10; iconSize: 12; horizontalPadding: 9
                                onClicked: studio.copyApiDiagnostic()
                            }
                        }

                        Flow {
                            visible: Boolean(studio.apiLastError && studio.apiLastError.network_info)
                            Layout.fillWidth: true
                            spacing: 6

                            StudioChip {
                                visible: Boolean(studio.apiLastError && studio.apiLastError.network_info && studio.apiLastError.network_info.route_summary)
                                text: String((studio.apiLastError && studio.apiLastError.network_info && studio.apiLastError.network_info.route_summary) || "")
                                tone: "neutral"
                                monospace: true
                                implicitHeight: 20
                            }
                            StudioChip {
                                visible: Boolean(studio.apiLastError && studio.apiLastError.network_info && studio.apiLastError.network_info.ssl_summary)
                                text: "SSL: " + String((studio.apiLastError && studio.apiLastError.network_info && studio.apiLastError.network_info.ssl_summary) || "")
                                tone: (studio.apiLastError && studio.apiLastError.network_info && studio.apiLastError.network_info.ssl_mode === "disabled") ? "red" : "neutral"
                                monospace: true
                                implicitHeight: 20
                            }
                        }

                        Text {
                            visible: Boolean(studio.apiLastError && studio.apiLastError.message)
                            Layout.fillWidth: true
                            text: String((studio.apiLastError && studio.apiLastError.message) || "")
                            color: studio.palette.text
                            font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.DemiBold
                            wrapMode: Text.Wrap
                            lineHeight: 1.25
                        }

                        Text {
                            visible: Boolean(studio.apiLastError && studio.apiLastError.hint)
                            Layout.fillWidth: true
                            text: "Gợi ý: " + String((studio.apiLastError && studio.apiLastError.hint) || "")
                            color: studio.palette.textSecondary
                            font.family: studio.sansFont; font.pixelSize: 11
                            wrapMode: Text.Wrap
                            lineHeight: 1.3
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: Math.max(76, diagTextArea.implicitHeight + 6)
                            radius: DesignTokens.rSm
                            color: studio.palette.bg
                            border.width: 1
                            border.color: studio.palette.border

                            TextArea {
                                id: diagTextArea
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top
                                anchors.margins: 2
                                readOnly: true
                                selectByMouse: true
                                text: studio.apiDiagnostic
                                color: studio.palette.textSecondary
                                font.family: studio.monoFont
                                font.pixelSize: 10
                                wrapMode: TextArea.Wrap
                                topPadding: 6
                                bottomPadding: 8
                                leftPadding: 8
                                rightPadding: 8
                                background: Item {}
                            }
                        }
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

                // Ngân sách Token & Trần Max Output Tokens
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 8
                    Text { text: "Ngân sách Token & Trần đầu ra (Max Tokens)"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 8
                        StudioTextField {
                            id: maxTokensIn
                            objectName: "apiMaxTokensField"
                            Layout.preferredWidth: 180; monospace: true; fontSize: 11
                            text: String(studio.appConfig.max_tokens || 8192)
                            placeholderText: "Max output tokens (8192)"
                        }
                        StudioTextField {
                            id: budgetCapIn; Layout.fillWidth: true; monospace: true; fontSize: 11
                            text: String(studio.budgetConfig.total_budget_tokens || 0)
                            placeholderText: "Trần tổng token (0 = không giới hạn)"
                        }
                        StudioButton {
                            text: "Lưu ngân sách"; variant: "secondary"; implicitHeight: 34; fontSize: 11
                            onClicked: {
                                var mt = parseInt(maxTokensIn.text) || studio.appConfig.max_tokens || 8192
                                studio.saveFullApiConfig(dlg.buildApiPayloadJson())
                                studio.saveBudgetConfig(JSON.stringify({ total_budget_tokens: parseInt(budgetCapIn.text) || 0, max_output_tokens: mt }))
                            }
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
