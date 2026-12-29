import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

// Hộp thoại Cài đặt gọn sạch: Kỹ năng | Theme | API | Dịch / Diff (giải thích chi tiết chuyển vào ? / tooltip)
Dialog {
    id: dlg
    objectName: "settingsDrawer"
    title: ""
    modal: true
    width: Math.min(1020, parent ? parent.width - 36 : 1020)
    height: Math.min(720, parent ? parent.height - 36 : 720)
    anchors.centerIn: parent
    padding: 0

    property int activeSection: 0 // 0=Skills, 1=Theme, 2=API, 3=Diff/Glossary
    property string editingSkillId: ""
    property string similarityMode: "strict"
    property string selectedPptxPath: ""
    property string selectedPptxName: ""
    property int previewSlideIdx: 0
    property bool showBeforeTheme: false
    property string exportThemeTargetId: ""
    property bool showExtractionDetails: false
    property string lastSyncedBaseUrl: ""
    property string lastSyncedModel: ""
    property string lastSyncedMaxTokens: "16384"
    property string lastSyncedTotalBudget: "1000000"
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


    function fontIndex(fontId) {
        var list = studio.fontFamilies || []
        for (var i = 0; i < list.length; i++)
            if (String(list[i].id || "") === String(fontId || "")) return i
        return 0
    }
    function patchFontSetting(key, idx) {
        var list = studio.fontFamilies || []
        if (idx < 0 || idx >= list.length) return
        var patch = {}; patch[key] = String(list[idx].id || "")
        studio.updateReportSettings(JSON.stringify(patch))
    }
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
            max_tokens: parseInt(maxTokensIn.text) || studio.appConfig.max_tokens || 16384,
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
        var bcfg = studio.budgetConfig || ({})
        var cfgBase = cfg.base_url || ""
        var cfgModel = cfg.model || ""
        var cfgMaxTok = String(cfg.max_tokens || 16384)
        var cfgTotalBud = String(bcfg.total_budget_tokens !== undefined ? bcfg.total_budget_tokens : 1000000)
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
        if (force || cfgMaxTok !== dlg.lastSyncedMaxTokens) {
            maxTokensIn.text = cfgMaxTok
            dlg.lastSyncedMaxTokens = cfgMaxTok
        }
        if (force || cfgTotalBud !== dlg.lastSyncedTotalBudget) {
            budgetCapIn.text = cfgTotalBud
            dlg.lastSyncedTotalBudget = cfgTotalBud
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

    function extractFileName(localPath) {
        var s = String(localPath || "").replace(/\\/g, "/").replace(/\/+$/, "")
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
        title: "Nhập Skill (.md)"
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
        title: "Chọn .pptx hoặc .zip chứa PPTX"
        fileMode: FileDialog.OpenFile
        nameFilters: studio.pptxOrZipFileFilters
        onAccepted: {
            dlg.selectedPptxPath = studio.normalizeLocalFilePath(selectedFile)
            dlg.selectedPptxName = dlg.extractFileName(dlg.selectedPptxPath)
            dlg.showBeforeTheme = false
        }
    }

    FileDialog {
        id: styleRefFilesDlg
        title: "Chọn ảnh mẫu, PPTX hoặc .zip"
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
        title: "Chọn chứng chỉ CA (.pem / .crt)"
        fileMode: FileDialog.OpenFile
        nameFilters: ["Chứng chỉ CA (*.pem *.crt *.cer)", "Tất cả tệp (*)"]
        onAccepted: {
            var localPath = studio.normalizeLocalFilePath(selectedFile)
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
            height: 50
            color: studio.palette.surfaceRaised
            radius: DesignTokens.rXl

            Rectangle {
                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                height: 12; color: parent.color
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 16; anchors.rightMargin: 12
                spacing: 10

                Rectangle {
                    width: 26; height: 26; radius: 7
                    color: studio.palette.accentSoft
                    border.width: 1; border.color: studio.palette.accentBorder
                    IconGlyph { anchors.centerIn: parent; name: "settings"; width: 14; height: 14; strokeColor: studio.palette.accentFg }
                }

                Text {
                    text: "Cài đặt"
                    color: studio.palette.text
                    font.family: studio.sansFont
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }

                Item { Layout.fillWidth: true }

                StudioSegmented {
                    compact: true
                    items: ["Kỹ năng", "Theme", "API", "Dịch / Diff"]
                    currentIndex: dlg.activeSection
                    onActivated: function(idx) { dlg.activeSection = idx }
                }

                StudioButton {
                    iconName: "x"
                    variant: "ghost"
                    implicitWidth: 28; implicitHeight: 28; iconSize: 15
                    tooltipText: "Đóng"
                    onClicked: dlg.close()
                }
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.border }

        // ==================== TAB 0: KỸ NĂNG .MD ====================
        ColumnLayout {
            visible: dlg.activeSection === 0
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.margins: 14; spacing: 10

            // Dải chọn nhanh kỹ năng theo chức năng / loại slide
            Rectangle {
                id: settingsSkillRoutingBar
                objectName: "settingsSkillRoutingBar"
                Layout.fillWidth: true
                implicitHeight: routeCol.implicitHeight + 14
                radius: DesignTokens.rMd
                color: studio.palette.surfaceRaised
                border.width: 1
                border.color: studio.palette.border

                ColumnLayout {
                    id: routeCol
                    anchors.fill: parent
                    anchors.margins: 7
                    spacing: 6

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Text {
                            text: "Áp dụng theo loại slide / chức năng"
                            color: studio.palette.text
                            font.family: studio.sansFont; font.pixelSize: 12; font.weight: Font.DemiBold
                        }
                        StudioHelpTip {
                            title: "Chọn kỹ năng theo chức năng"
                            text: "Mỗi nhóm bước/loại slide có thể gán 1 kỹ năng cụ thể. Hệ thống áp dụng trực tiếp vào prompt, ghi rõ trong Nhật ký và tự lưu."
                            iconSize: 12
                        }
                        Item { Layout.fillWidth: true }
                        StudioButton {
                            text: "Mặc định"
                            variant: "ghost"
                            implicitHeight: 24; fontSize: 10; horizontalPadding: 8
                            tooltipText: "Khôi phục 5 kỹ năng mặc định"
                            onClicked: studio.resetSkillAssignments()
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 7
                        Repeater {
                            model: studio.skillSlots
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 2
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.short_label || modelData.label
                                    color: studio.palette.textMuted
                                    font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium
                                    elide: Text.ElideRight
                                }
                                StudioDropdown {
                                    objectName: "settingsSkillSlot_" + modelData.key
                                    Layout.fillWidth: true
                                    compact: true
                                    popupMinWidth: 220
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

            RowLayout {
                Layout.fillWidth: true; Layout.fillHeight: true
                spacing: 14

            ColumnLayout {
                Layout.preferredWidth: 310; Layout.fillHeight: true; spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Text { text: "Kỹ năng .md"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold }
                    StudioHelpTip {
                        title: "Agent Skills (.md)"
                        text: "Chỉ dẫn văn bản chuẩn Agent Skills (progressive disclosure). Bật/tắt để nạp đúng kỹ năng theo bước."
                    }
                    Item { Layout.fillWidth: true }
                    StudioButton {
                        text: "Nhập .md"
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
                        height: 62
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
                                    Item { Layout.fillWidth: true }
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
                        text: dlg.editingSkillId ? dlg.editingSkillId : "Chọn skill"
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
                        text: "Xuất"; iconName: "export"; variant: "secondary"
                        implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                        tooltipText: "Xuất tệp .md"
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
        }

        // ==================== TAB 1: THEME & BỐ CỤC ====================
        Flickable {
            visible: dlg.activeSection === 1
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: width; contentHeight: stCol.implicitHeight + 28; clip: true
            ScrollBar.vertical: StudioScrollBar {}

            ColumnLayout {
                id: stCol
                width: parent.width - 28; x: 14; y: 14; spacing: 14


                // -------- KHỐI 0: FONT & CỠ CHỮ SLIDE --------
                Rectangle {
                    objectName: "fontSettingsBlock"
                    Layout.fillWidth: true
                    implicitHeight: fontCol.implicitHeight + 22
                    radius: DesignTokens.rLg
                    color: studio.palette.surfaceRaised
                    border.width: 1
                    border.color: studio.palette.border

                    ColumnLayout {
                        id: fontCol
                        anchors.fill: parent
                        anchors.margins: 11
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true; spacing: 7
                            IconGlyph { name: "file-text"; width: 15; height: 15; strokeColor: studio.palette.accentFg }
                            Text {
                                text: "Font & cỡ chữ"
                                color: studio.palette.text
                                font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold
                            }
                            StudioHelpTip {
                                title: "Font & cỡ chữ slide"
                                text: "Áp dụng đồng nhất live view và file PPTX xuất ra, đổi là thấy ngay. Chỉ dùng font cơ bản Windows có sẵn (Calibri/Arial/Times New Roman/Consolas/Courier New/Segoe UI/Tahoma/Verdana), không nhúng font vào file để tránh lỗi Cannot be installed. Để 'Theo theme' nếu không muốn ghi đè."
                            }
                            Item { Layout.fillWidth: true }
                            StudioButton {
                                text: "Mặc định"; variant: "ghost"
                                implicitHeight: 26; fontSize: 11; horizontalPadding: 8
                                tooltipText: "Khôi phục font/cỡ chữ về theme"
                                onClicked: studio.resetFontSettings()
                            }
                        }

                        GridLayout {
                            Layout.fillWidth: true; columns: 3; columnSpacing: 8; rowSpacing: 3
                            Repeater {
                                model: [
                                    { key: "font_family", label: "Font chính" },
                                    { key: "title_font_family", label: "Font phụ / tiêu đề" },
                                    { key: "mono_font", label: "Font mono / số liệu" }
                                ]
                                ColumnLayout {
                                    Layout.fillWidth: true; spacing: 3
                                    Text {
                                        text: modelData.label
                                        color: studio.palette.textMuted
                                        font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium
                                    }
                                    StudioDropdown {
                                        objectName: "fontDropdown_" + modelData.key
                                        Layout.fillWidth: true; compact: true; popupMinWidth: 260
                                        model: studio.fontFamilies
                                        textRole: "label"
                                        currentIndex: dlg.fontIndex(studio.reportSettings[modelData.key] || "")
                                        onActivated: function(idx) { dlg.patchFontSetting(modelData.key, idx) }
                                    }
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true; spacing: 8
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 3
                                Text {
                                    text: "Cỡ chữ cơ sở"
                                    color: studio.palette.textMuted
                                    font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium
                                }
                                StudioDropdown {
                                    objectName: "fontBaseSizeDropdown"
                                    Layout.fillWidth: true; compact: true
                                    model: [{v:0,label:"Theo theme"},{v:10,label:"10 pt"},{v:11,label:"11 pt"},{v:12,label:"12 pt"},{v:13,label:"13 pt"},{v:14,label:"14 pt"},{v:15,label:"15 pt"},{v:16,label:"16 pt"},{v:17,label:"17 pt"},{v:18,label:"18 pt"}]
                                    textRole: "label"
                                    currentIndex: {
                                        var v = Number(studio.reportSettings.base_font_size || 0)
                                        return v <= 0 ? 0 : Math.max(1, Math.min(9, v - 9))
                                    }
                                    onActivated: function(idx) {
                                        var vals = [0,10,11,12,13,14,15,16,17,18]
                                        studio.updateReportSettings(JSON.stringify({base_font_size: vals[idx] || 0}))
                                    }
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 3
                                Text {
                                    text: "Phóng chữ slide"
                                    color: studio.palette.textMuted
                                    font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium
                                }
                                StudioDropdown {
                                    objectName: "fontScaleDropdown"
                                    Layout.fillWidth: true; compact: true
                                    model: [{v:0.8,label:"80%"},{v:0.9,label:"90%"},{v:1.0,label:"100%"},{v:1.1,label:"110%"},{v:1.2,label:"120%"},{v:1.3,label:"130%"},{v:1.4,label:"140%"}]
                                    textRole: "label"
                                    currentIndex: {
                                        var v = Number(studio.reportSettings.slide_font_scale || 1.0)
                                        var vals = [0.8,0.9,1.0,1.1,1.2,1.3,1.4]
                                        var best = 2, bd = 9
                                        for (var i = 0; i < vals.length; i++) {
                                            var d = Math.abs(vals[i] - v)
                                            if (d < bd) { bd = d; best = i }
                                        }
                                        return best
                                    }
                                    onActivated: function(idx) {
                                        var vals = [0.8,0.9,1.0,1.1,1.2,1.3,1.4]
                                        studio.updateReportSettings(JSON.stringify({slide_font_scale: vals[idx] || 1.0}))
                                    }
                                }
                            }
                            Rectangle {
                                Layout.fillWidth: true; Layout.preferredWidth: 340
                                implicitHeight: 70; radius: DesignTokens.rMd
                                color: studio.activeSlideTheme.bg_color || studio.palette.surface
                                border.width: 1; border.color: studio.palette.border
                                ColumnLayout {
                                    anchors.fill: parent; anchors.margins: 8; spacing: 1
                                    Text {
                                        text: "Báo cáo kỹ thuật — Tiêu đề"
                                        color: studio.activeSlideTheme.text_color || studio.palette.text
                                        font.family: studio.resolvePreviewFont(studio.activeSlideTheme.title_font_family || "")
                                        font.pixelSize: Math.round(15 * Number(studio.activeSlideTheme.font_size_factor || 1))
                                        font.weight: Font.Bold; elide: Text.ElideRight; Layout.fillWidth: true
                                    }
                                    Text {
                                        text: "Nội dung chính: OEE đạt 87,4% trong kỳ đo."
                                        color: studio.activeSlideTheme.text_color || studio.palette.text
                                        font.family: studio.resolvePreviewFont(studio.activeSlideTheme.font_family || "")
                                        font.pixelSize: Math.round(11 * Number(studio.activeSlideTheme.font_size_factor || 1))
                                        elide: Text.ElideRight; Layout.fillWidth: true
                                    }
                                    Text {
                                        text: "PLC-05 · 250T · ±0,02 mm"
                                        color: studio.activeSlideTheme.muted_color || studio.palette.textMuted
                                        font.family: studio.resolvePreviewFont(studio.activeSlideTheme.mono_font || "")
                                        font.pixelSize: Math.round(10 * Number(studio.activeSlideTheme.font_size_factor || 1))
                                        elide: Text.ElideRight; Layout.fillWidth: true
                                    }
                                }
                            }
                        }
                    }
                }

                // -------- KHỐI 1: TẠO THEME TỪ PPTX --------
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: pptxStudioCol.implicitHeight + 22
                    radius: DesignTokens.rLg
                    color: studio.palette.surfaceRaised
                    border.width: 1
                    border.color: studio.palette.border

                    ColumnLayout {
                        id: pptxStudioCol
                        anchors.fill: parent
                        anchors.margins: 11
                        spacing: 9

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 7

                            IconGlyph { name: "palette"; width: 15; height: 15; strokeColor: studio.palette.accentFg }

                            Text {
                                text: "Tạo từ PPTX"
                                color: studio.palette.text
                                font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold
                            }

                            StudioHelpTip {
                                title: "Tạo theme từ PPTX / ZIP"
                                text: "Prompt trống = trích nguyên bản 0 token. Nhập prompt nếu muốn AI tinh chỉnh màu/font/bo góc.\n" + (studio.corporateZipHint || "")
                            }

                            Item { Layout.fillWidth: true }

                            StudioButton {
                                text: "Ảnh mẫu"
                                iconName: "image"
                                variant: "ghost"
                                implicitHeight: 26; fontSize: 11; iconSize: 12; horizontalPadding: 8
                                tooltipText: "Trích bảng màu từ ảnh mẫu"
                                onClicked: styleRefFilesDlg.open()
                            }
                            StudioButton {
                                text: "Nhập"
                                iconName: "import"
                                variant: "secondary"
                                implicitHeight: 26; fontSize: 11; iconSize: 12; horizontalPadding: 8
                                tooltipText: "Nhập theme.json"
                                onClicked: importThemeJsonDlg.open()
                            }
                            StudioButton {
                                text: "Xuất"
                                iconName: "export"
                                variant: "secondary"
                                implicitHeight: 26; fontSize: 11; iconSize: 12; horizontalPadding: 8
                                tooltipText: "Xuất theme.json"
                                onClicked: {
                                    dlg.exportThemeTargetId = (studio.extractedStyle && studio.extractedStyle.theme) ? "__extracted__" : ""
                                    exportThemeJsonDlg.open()
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 7

                            StudioButton {
                                text: dlg.selectedPptxName.length > 0 ? dlg.selectedPptxName : "Chọn PPTX"
                                iconName: "slide"
                                variant: dlg.selectedPptxName.length > 0 ? "accentSoft" : "secondary"
                                implicitHeight: 32
                                Layout.preferredWidth: Math.min(196, Math.max(120, implicitWidth))
                                fontSize: 11; iconSize: 13; horizontalPadding: 10
                                tooltipText: dlg.selectedPptxPath || "Chọn tệp .pptx hoặc .zip chứa 1 PPTX"
                                onClicked: pptxThemeFileDlg.open()
                            }

                            StudioTextField {
                                id: themePromptInput
                                Layout.fillWidth: true
                                implicitHeight: 32
                                fontSize: 11
                                placeholderText: "Prompt tinh chỉnh (trống = giữ gốc)..."
                                onAccepted: {
                                    if (dlg.selectedPptxPath.length > 0 && !studio.isAnalyzingStyle) {
                                        dlg.showBeforeTheme = false
                                        studio.analyzeThemeFromPptx(dlg.selectedPptxPath, themePromptInput.text, dlg.similarityMode)
                                    }
                                }
                            }

                            StudioDropdown {
                                implicitWidth: 116; compact: true
                                model: [
                                    { v: "strict", label: "Giống chặt" },
                                    { v: "inspired", label: "Cảm hứng" },
                                    { v: "colors_only", label: "Chỉ màu" }
                                ]
                                textRole: "label"
                                currentIndex: dlg.similarityMode === "strict" ? 0 : (dlg.similarityMode === "colors_only" ? 2 : 1)
                                onActivated: function(idx) {
                                    var vals = ["strict", "inspired", "colors_only"]
                                    dlg.similarityMode = vals[idx] || "strict"
                                }
                            }

                            StudioButton {
                                text: studio.isAnalyzingStyle ? "Đang chạy..." : "Phân tích"
                                iconName: studio.isAnalyzingStyle ? "refresh" : "play"
                                variant: "primary"
                                enabled: dlg.selectedPptxPath.length > 0 && !studio.isAnalyzingStyle
                                implicitHeight: 32; fontSize: 11; iconSize: 12; horizontalPadding: 12
                                onClicked: {
                                    dlg.showBeforeTheme = false
                                    studio.analyzeThemeFromPptx(dlg.selectedPptxPath, themePromptInput.text, dlg.similarityMode)
                                }
                            }
                        }

                        // Preview slide thật + chỉnh token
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

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 55
                                    spacing: 8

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
                                            items: ["Sau AI", "Gốc"]
                                            currentIndex: dlg.showBeforeTheme ? 1 : 0
                                            onActivated: function(idx) { dlg.showBeforeTheme = (idx === 1) }
                                        }

                                        Item { Layout.fillWidth: true }

                                        StudioChip {
                                            property var wcag: (studio.extractedStyle && studio.extractedStyle.wcag_summary) || ({})
                                            property bool ok: Boolean(wcag.passed)
                                            text: (ok ? "AA " : "Sửa ") + Number(wcag.text_ratio || 4.5).toFixed(1) + ":1"
                                            tone: ok ? "green" : "amber"
                                            monospace: true
                                            clickable: !ok
                                            implicitHeight: 22
                                            tooltipText: ok ? "Đạt tương phản WCAG AA" : "Bấm để tự sửa tương phản WCAG AA"
                                            onClicked: studio.autoFixExtractedContrast()
                                        }
                                    }

                                    Rectangle {
                                        id: previewStageBox
                                        Layout.fillWidth: true
                                        implicitHeight: 256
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

                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 6
                                        StudioChip {
                                            text: (studio.extractedStyle && studio.extractedStyle.usage && studio.extractedStyle.usage.total_tokens > 0)
                                                  ? (String(studio.extractedStyle.usage.total_tokens) + " tok")
                                                  : "0 tok"
                                            monospace: true
                                            tone: (studio.extractedStyle && studio.extractedStyle.usage && studio.extractedStyle.usage.total_tokens > 0) ? "accent" : "green"
                                            implicitHeight: 20
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            text: studio.extractedStyle.vision_notice || "Đã trích xuất."
                                            color: studio.palette.textSecondary
                                            font.family: studio.sansFont; font.pixelSize: 10
                                            elide: Text.ElideRight
                                        }
                                        StudioHelpTip {
                                            title: "Chi tiết trích xuất"
                                            text: {
                                                var rep = (studio.extractedStyle && studio.extractedStyle.extraction_report) || ({})
                                                var ex = (rep.extracted || []).join("\n• ")
                                                var ms = (rep.missing || []).join("\n• ")
                                                var out = ""
                                                if (ex.length > 0) out += "Trích được:\n• " + ex
                                                if (ms.length > 0) out += (out.length > 0 ? "\n\n" : "") + "Mặc định:\n• " + ms
                                                return out.length > 0 ? out : (studio.extractedStyle.vision_notice || "Đã trích xuất theme.")
                                            }
                                            popupWidth: 320
                                        }
                                    }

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
                                    }
                                }

                                // CỘT PHẢI: Chỉnh token gọn
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 45
                                    spacing: 8

                                    ColumnLayout {
                                        Layout.fillWidth: true; spacing: 3
                                        Text { text: "Tên"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold }
                                        StudioTextField {
                                            id: themeNameField
                                            Layout.fillWidth: true; implicitHeight: 30; fontSize: 12
                                            text: (studio.extractedStyle.theme && studio.extractedStyle.theme.name) || ""
                                            placeholderText: "Tên theme..."
                                            onEditingFinished: studio.updateExtractedStyleField("name", text)
                                        }
                                    }

                                    GridLayout {
                                        Layout.fillWidth: true
                                        columns: 2
                                        columnSpacing: 8
                                        rowSpacing: 6

                                        ColumnLayout {
                                            Layout.fillWidth: true; spacing: 2
                                            Text { text: "Nền"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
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

                                        ColumnLayout {
                                            Layout.fillWidth: true; spacing: 2
                                            Text { text: "Bề mặt"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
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

                                        ColumnLayout {
                                            Layout.fillWidth: true; spacing: 2
                                            Text { text: "Chữ"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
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

                                        ColumnLayout {
                                            Layout.fillWidth: true; spacing: 2
                                            Text { text: "Nhấn"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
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

                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 8
                                        ColumnLayout {
                                            Layout.fillWidth: true; spacing: 2
                                            Text { text: "Font"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                                            StudioTextField {
                                                Layout.fillWidth: true; implicitHeight: 28; fontSize: 11
                                                text: (studio.extractedStyle.theme && studio.extractedStyle.theme.font_family) || ""
                                                placeholderText: "Calibri"
                                                onEditingFinished: studio.updateExtractedStyleField("font_family", text)
                                            }
                                        }
                                        ColumnLayout {
                                            Layout.preferredWidth: 68; spacing: 2
                                            Text { text: "Cỡ"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                                            StudioTextField {
                                                Layout.fillWidth: true; implicitHeight: 28; monospace: true; fontSize: 11
                                                text: String((studio.extractedStyle.theme && studio.extractedStyle.theme.base_font_size) || 13)
                                                placeholderText: "13"
                                                onEditingFinished: studio.updateExtractedStyleField("base_font_size", text)
                                            }
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true; spacing: 3
                                        Text { text: "Bo góc"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                                        RowLayout {
                                            Layout.fillWidth: true; spacing: 4
                                            Repeater {
                                                model: [0, 4, 6, 10, 14]
                                                StudioChip {
                                                    Layout.fillWidth: true
                                                    property int curR: (studio.extractedStyle.theme && studio.extractedStyle.theme.corner_radius !== undefined) ? Number(studio.extractedStyle.theme.corner_radius) : 6
                                                    text: modelData === 0 ? "0" : (modelData + "px")
                                                    monospace: true
                                                    clickable: true
                                                    active: curR === modelData
                                                    implicitHeight: 24
                                                    onClicked: studio.updateExtractedStyleField("corner_radius", String(modelData))
                                                }
                                            }
                                        }
                                    }

                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 6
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
                                            text: "WCAG"
                                            iconName: "shield"
                                            variant: "ghost"
                                            implicitHeight: 24; fontSize: 10; iconSize: 11; horizontalPadding: 7
                                            tooltipText: "Tự chỉnh tương phản đạt WCAG AA"
                                            onClicked: studio.autoFixExtractedContrast()
                                        }
                                    }

                                    Item { Layout.fillHeight: true }

                                    RowLayout {
                                        Layout.fillWidth: true; spacing: 6
                                        StudioButton {
                                            Layout.fillWidth: true
                                            text: "Lưu"
                                            iconName: "save"
                                            variant: "primary"
                                            implicitHeight: 30; fontSize: 11; iconSize: 13
                                            onClicked: studio.saveExtractedStyleAsTheme(themeNameField.text)
                                        }
                                        StudioButton {
                                            Layout.fillWidth: true
                                            text: "Áp dụng"
                                            iconName: "check"
                                            variant: "accentSoft"
                                            implicitHeight: 30; fontSize: 11; iconSize: 13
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

                // -------- KHỐI 2: THEME TÙY CHỈNH --------
                ColumnLayout {
                    visible: studio.customThemesList.length > 0
                    Layout.fillWidth: true; spacing: 8
                    Text {
                        text: "TÙY CHỈNH (" + studio.customThemesList.length + ")"
                        color: studio.palette.textMuted
                        font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold; font.letterSpacing: 0.9
                    }

                    Flow {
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
                                        tooltipText: "Nhân bản"
                                        onClicked: studio.duplicateThemeById(modelData.id)
                                    }
                                    StudioButton {
                                        iconName: "export"
                                        variant: "secondary"
                                        implicitWidth: 26; implicitHeight: 24; iconSize: 11
                                        tooltipText: "Xuất JSON"
                                        onClicked: { dlg.exportThemeTargetId = modelData.id; exportThemeJsonDlg.open() }
                                    }
                                    StudioButton {
                                        iconName: "trash"
                                        variant: "danger"
                                        implicitWidth: 26; implicitHeight: 24; iconSize: 11
                                        tooltipText: "Xóa"
                                        onClicked: studio.deleteCustomThemeById(modelData.id)
                                    }
                                }
                            }
                        }
                    }
                }

                // -------- KHỐI 3: 6 THEME MẶC ĐỊNH --------
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 8
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Text { text: "THEME MẶC ĐỊNH"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold; font.letterSpacing: 0.9 }
                        StudioHelpTip {
                            title: "6 Hệ Thiết Kế chuẩn WCAG AA"
                            text: "6 ngôn ngữ thị giác khác biệt hoàn toàn (Editorial, Data Journalism, Swiss, Blueprint, Glass, Duotone). Rê chuột lên thẻ để xem loại báo cáo phù hợp, bấm để áp dụng."
                        }
                        Item { Layout.fillWidth: true }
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

                // -------- KHỐI 4: 14 BỐ CỤC SLIDE --------
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 6
                    RowLayout {
                        Layout.fillWidth: true; spacing: 6
                        Text { text: "BỐ CỤC SLIDE (14)"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold; font.letterSpacing: 0.9 }
                        StudioHelpTip {
                            title: "Thêm slide mẫu"
                            text: "Bấm vào một bố cục để thêm slide mới vào bộ báo cáo."
                        }
                        Item { Layout.fillWidth: true }
                    }
                    GridLayout {
                        Layout.fillWidth: true; columns: 4; columnSpacing: 7; rowSpacing: 7
                        Repeater {
                            model: studio.archetypesList
                            Rectangle {
                                Layout.fillWidth: true; implicitHeight: 36; radius: DesignTokens.rMd
                                property bool isCurrent: studio.selectedSlide.layout === modelData.layout
                                color: isCurrent
                                       ? (archMa.containsMouse ? studio.palette.selectedHoverBg : studio.palette.selectedBg)
                                       : (archMa.containsMouse ? studio.palette.surfaceHover : studio.palette.surfaceRaised)
                                border.width: 1; border.color: isCurrent ? studio.palette.selectedBorder : studio.palette.border
                                Behavior on color { ColorAnimation { duration: DesignTokens.animFast } }

                                RowLayout {
                                    anchors.fill: parent; anchors.leftMargin: 9; anchors.rightMargin: 8; spacing: 5
                                    Text { text: modelData.label || ""; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium; Layout.fillWidth: true; elide: Text.ElideRight }
                                    Text { text: modelData.layout || ""; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9 }
                                }
                                MouseArea {
                                    id: archMa
                                    anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        studio.addSlide(modelData.layout)
                                        dlg.close()
                                    }
                                }
                                ToolTip.visible: archMa.containsMouse
                                ToolTip.delay: 380
                                ToolTip.text: (modelData.label || "") + " (" + (modelData.variants || []).join(" · ") + ")"
                            }
                        }
                    }
                }
            }
        }

        // ==================== TAB 2: API, MẠNG & NGÂN SÁCH (GỌN SẠCH) ====================
        Flickable {
            visible: dlg.activeSection === 2
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: width; contentHeight: apiCol.implicitHeight + 26; clip: true
            ScrollBar.vertical: StudioScrollBar {}

            ColumnLayout {
                id: apiCol; width: parent.width - 28; x: 14; y: 12; spacing: 10

                // Dải riêng tư 1 dòng gọn (chi tiết & đường dẫn config nằm trong ?)
                Rectangle {
                    Layout.fillWidth: true
                    height: 32
                    radius: DesignTokens.rMd
                    color: studio.palette.ragGreenSoft
                    border.width: 1
                    border.color: DesignTokens.withAlpha(studio.palette.ragGreen, 0.45)

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10; anchors.rightMargin: 8
                        spacing: 7
                        IconGlyph { name: "shield"; width: 14; height: 14; strokeColor: studio.palette.ragGreen }
                        Text {
                            Layout.fillWidth: true
                            text: "Lưu cục bộ (chmod 600) · Không telemetry"
                            color: studio.palette.text
                            font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                            elide: Text.ElideRight
                        }
                        StudioHelpTip {
                            title: "Quyền riêng tư"
                            text: studio.privacyNotice + "\n\nTệp cấu hình: " + (studio.appConfig.config_path || "~/.industrial-report-studio/config.json")
                            popupWidth: 320
                        }
                    }
                }

                // Khối Kết nối API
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
                            spacing: 7
                            Text {
                                text: "Kết nối API"
                                color: studio.palette.text
                                font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold
                            }
                            StudioHelpTip {
                                title: "OpenAI-Compatible & Region"
                                text: "Chọn nhà cung cấp để điền nhanh Base URL (không ghi đè API key hay Model).\n• Gateway nội bộ: chọn 'Tùy chỉnh' rồi dán Base URL nội bộ (vd https://ai-gateway.corp.local/v1).\n• DashScope công cộng: API key gắn cố định theo region (Bắc Kinh / Singapore / Mỹ / Hồng Kông)."
                                popupWidth: 320
                            }
                            Item { Layout.fillWidth: true }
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

                        // Nhà cung cấp
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            Text {
                                text: "Nhà cung cấp"
                                color: studio.palette.textSecondary
                                font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                            }
                            StudioDropdown {
                                id: providerPresetDropdown
                                objectName: "apiProviderPresetDropdown"
                                Layout.fillWidth: true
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
                        }

                        // Base URL + API Key
                        GridLayout {
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: 12
                            rowSpacing: 5

                            RowLayout {
                                spacing: 4
                                Text { text: "Base URL"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                                StudioHelpTip {
                                    text: "Tự chuẩn hóa /v1 và tự cắt /chat/completions nếu dán nhầm."
                                    iconSize: 12
                                }
                            }
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                Text { text: "API Key"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium; Layout.fillWidth: true }
                                Text {
                                    visible: Boolean(studio.appConfig.has_api_key)
                                    text: studio.appConfig.api_key_source === "env" ? "Đã lưu (env)" : "Đã lưu"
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
                                    placeholderText: studio.appConfig.has_api_key ? studio.appConfig.api_key_masked : "sk-..."
                                }
                                StudioButton {
                                    visible: Boolean(studio.appConfig.has_api_key)
                                    text: "Xóa"
                                    variant: "ghost"
                                    implicitHeight: 34; fontSize: 10; horizontalPadding: 8
                                    tooltipText: "Xóa API key đã lưu"
                                    onClicked: { keyIn.text = ""; studio.clearApiKey() }
                                }
                            }
                        }

                        // Thanh hành động
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 7
                            Layout.topMargin: 2

                            StudioButton {
                                objectName: "fetchModelsBtn"
                                text: studio.isApiBusy ? "Đang tải..." : "Tải model"
                                iconName: "refresh"
                                variant: "primary"
                                enabled: !studio.isApiBusy
                                implicitHeight: 30; fontSize: 11; iconSize: 12; horizontalPadding: 11
                                tooltipText: "Tải danh sách model từ cấu hình đang nhập & tự lưu khi thành công"
                                onClicked: studio.fetchModelsWithConfig(dlg.buildApiPayloadJson())
                            }
                            StudioButton {
                                objectName: "testApiConnectionBtn"
                                text: "Kiểm tra"
                                iconName: "ok"
                                variant: "secondary"
                                enabled: !studio.isApiBusy
                                implicitHeight: 30; fontSize: 11; iconSize: 12; horizontalPadding: 10
                                tooltipText: "Test kết nối ngay bằng cấu hình đang nhập"
                                onClicked: studio.testApiConnectionWithConfig(dlg.buildApiPayloadJson())
                            }
                            StudioButton {
                                objectName: "saveApiConfigBtn"
                                text: "Lưu"
                                iconName: "save"
                                variant: "secondary"
                                enabled: !studio.isApiBusy
                                implicitHeight: 30; fontSize: 11; iconSize: 12; horizontalPadding: 10
                                onClicked: studio.saveFullApiConfig(dlg.buildApiPayloadJson())
                            }
                            Item { Layout.fillWidth: true }
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

                        // Model chính, Model phụ, Context Window, Reasoning
                        GridLayout {
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: 12
                            rowSpacing: 5

                            Text {
                                text: "Model chính (" + (studio.availableModels ? studio.availableModels.length : 0) + ")"
                                color: studio.palette.textSecondary
                                font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                            }
                            RowLayout {
                                spacing: 4
                                Text { text: "Model phụ"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                                StudioHelpTip { text: "Model giá rẻ tùy chọn cho tác vụ nhẹ (để trống = dùng model chính)."; iconSize: 12 }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                StudioDropdown {
                                    id: loadedModelsDropdown
                                    objectName: "apiLoadedModelsDropdown"
                                    Layout.preferredWidth: 205
                                    compact: true
                                    popupMinWidth: 250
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
                                    placeholderText: "qwen3.8-flash"
                                }
                            }

                            StudioTextField {
                                id: cheapModelIn
                                Layout.fillWidth: true
                                implicitHeight: 30
                                monospace: true; fontSize: 11
                                text: studio.appConfig.cheap_model || ""
                                placeholderText: "qwen-turbo (tùy chọn)"
                            }

                            RowLayout {
                                spacing: 4
                                Text { text: "Context Window"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                                StudioHelpTip { text: "Ngưỡng token cảnh báo cục bộ (mặc định 250.000)."; iconSize: 12 }
                            }
                            RowLayout {
                                spacing: 4
                                Text { text: "Reasoning Effort"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                                StudioHelpTip { text: "Mức suy luận (low/medium/high). Tự bỏ qua nếu provider không hỗ trợ."; iconSize: 12 }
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

                // Khối Mạng & Bảo mật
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
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 7

                            IconGlyph { name: "globe"; width: 15; height: 15; strokeColor: studio.palette.accentFg }
                            Text {
                                text: "Mạng & Bảo mật"
                                color: studio.palette.text
                                font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold
                            }
                            StudioHelpTip {
                                title: "Mạng công ty"
                                text: "Hỗ trợ Proxy hệ thống / thủ công / tắt, NO_PROXY, chứng chỉ Root CA nội bộ (.pem/.crt) và Header phụ dạng JSON (lưu chmod 600, không lộ trong log)."
                                popupWidth: 320
                            }
                            Item { Layout.fillWidth: true }
                            StudioChip {
                                text: dlg.proxyModeSelected === "system"
                                      ? "Proxy: Hệ thống"
                                      : (dlg.proxyModeSelected === "manual" ? "Proxy: Thủ công" : "Proxy: Tắt")
                                monospace: true
                                tone: dlg.proxyModeSelected === "off" ? "neutral" : "accent"
                                implicitHeight: 20
                            }
                            StudioChip {
                                text: !dlg.verifySslEnabled
                                      ? "SSL: TẮT"
                                      : (caBundleIn.text.trim().length > 0 ? "SSL: CA" : "SSL: Bật")
                                monospace: true
                                tone: !dlg.verifySslEnabled ? "red" : (caBundleIn.text.trim().length > 0 ? "green" : "neutral")
                                implicitHeight: 20
                            }
                        }

                        // Proxy & NO_PROXY
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                Text {
                                    text: "Proxy"
                                    color: studio.palette.textSecondary
                                    font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                                }

                                StudioSegmented {
                                    id: proxyModeSegmented
                                    objectName: "apiProxyModeSegmented"
                                    compact: true
                                    items: ["Hệ thống", "Thủ công", "Tắt"]
                                    currentIndex: dlg.proxyModeToIndex(dlg.proxyModeSelected)
                                    onActivated: function(idx) {
                                        dlg.proxyModeSelected = dlg.indexToProxyMode(idx)
                                    }
                                }

                                StudioHelpTip {
                                    text: "Hệ thống: tự đọc Windows/macOS/env proxy.\nThủ công: dùng URL proxy riêng.\nTắt: kết nối thẳng, bỏ qua mọi proxy."
                                    iconSize: 12
                                }

                                Item { Layout.fillWidth: true }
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
                                        text: "Proxy URL"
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

                                RowLayout {
                                    spacing: 4
                                    Text { text: "NO_PROXY"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                                    StudioHelpTip { text: "Danh sách host bỏ qua proxy (hỗ trợ *.domain, hậu tố domain)."; iconSize: 12 }
                                }

                                StudioTextField {
                                    id: proxyUrlIn
                                    objectName: "apiProxyUrlField"
                                    visible: dlg.proxyModeSelected === "manual"
                                    Layout.fillWidth: true
                                    implicitHeight: 30
                                    monospace: true; fontSize: 11
                                    text: studio.appConfig.proxy_url || ""
                                    placeholderText: "http://proxy.corp.local:8080"
                                }

                                StudioTextField {
                                    id: noProxyIn
                                    objectName: "apiNoProxyField"
                                    Layout.fillWidth: true
                                    implicitHeight: 30
                                    monospace: true; fontSize: 11
                                    text: studio.appConfig.no_proxy || ""
                                    placeholderText: "localhost,127.0.0.1,*.corp.local"
                                }
                            }
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

                        // Chứng chỉ CA & SSL
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            RowLayout {
                                spacing: 4
                                Text { text: "Chứng chỉ CA"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                                StudioHelpTip { text: "File .pem / .crt khi gateway/proxy công ty ký bằng Root CA riêng (trống = kho chứng chỉ mặc định)."; iconSize: 12 }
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
                                    placeholderText: "C:\\certs\\corp-root-ca.pem (tùy chọn)"
                                }
                                StudioButton {
                                    objectName: "browseCaBundleBtn"
                                    text: "Chọn CA"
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
                                spacing: 7

                                StudioSwitch {
                                    id: disableSslSwitch
                                    objectName: "apiDisableSslSwitch"
                                    checked: !dlg.verifySslEnabled
                                    onToggled: function(isDisabled) {
                                        dlg.verifySslEnabled = !isDisabled
                                    }
                                }
                                Text {
                                    text: "Tắt xác minh SSL"
                                    color: !dlg.verifySslEnabled ? studio.palette.ragRed : studio.palette.textSecondary
                                    font.family: studio.sansFont; font.pixelSize: 11
                                    font.weight: !dlg.verifySslEnabled ? Font.DemiBold : Font.Normal
                                }
                                StudioHelpTip { text: "Mặc định BẬT xác minh TLS. Chỉ tắt tạm khi chẩn đoán; khuyến nghị dùng file CA nội bộ."; iconSize: 12 }
                                Item { Layout.fillWidth: true }
                            }

                            Rectangle {
                                id: sslDangerWarningBox
                                objectName: "apiSslDangerWarning"
                                visible: !dlg.verifySslEnabled
                                Layout.fillWidth: true
                                implicitHeight: sslWarnText.implicitHeight + 12
                                radius: DesignTokens.rSm
                                color: studio.palette.ragRedSoft
                                border.width: 1
                                border.color: studio.palette.ragRed

                                Text {
                                    id: sslWarnText
                                    anchors.fill: parent
                                    anchors.margins: 6
                                    text: "Cảnh báo bảo mật: Bỏ qua xác minh TLS (rủi ro MITM). Khuyến nghị chọn file CA nội bộ."
                                    color: studio.palette.ragRed
                                    font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold
                                    wrapMode: Text.Wrap
                                }
                            }
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.borderSubtle }

                        // Header phụ
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 5

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                Text {
                                    text: "Header phụ (JSON)"
                                    color: studio.palette.textSecondary
                                    font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                                }
                                StudioHelpTip {
                                    text: "Gửi kèm mọi request (cấm ghi đè Authorization / Host / Content-Length). Giá trị lưu cục bộ chmod 600, không lộ trong log. Nhập {} để xóa."
                                    iconSize: 12
                                }
                                Item { Layout.fillWidth: true }
                                Text {
                                    visible: Boolean(studio.appConfig.has_extra_headers)
                                    text: (studio.appConfig.extra_headers_count || 0) + " header: " + ((studio.appConfig.extra_header_keys || []).join(", "))
                                    color: studio.palette.ragGreen
                                    font.family: studio.monoFont; font.pixelSize: 10
                                }
                                StudioButton {
                                    visible: Boolean(studio.appConfig.has_extra_headers)
                                    text: "Xóa"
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
                                                 ? "Đã lưu (trống = giữ nguyên, {} = xóa)"
                                                 : '{"X-Api-Version": "2024-10"}'
                            }
                        }
                    }
                }

                // Khối Chẩn đoán lỗi (chỉ hiện khi có lỗi)
                Rectangle {
                    id: apiDiagCard
                    objectName: "apiDiagnosticCard"
                    visible: studio.apiDiagnostic.length > 0
                    Layout.fillWidth: true
                    implicitHeight: diagCol.implicitHeight + 18
                    radius: DesignTokens.rLg
                    color: studio.palette.ragRedSoft
                    border.width: 1
                    border.color: DesignTokens.withAlpha(studio.palette.ragRed, 0.65)

                    ColumnLayout {
                        id: diagCol
                        anchors.fill: parent
                        anchors.margins: 9
                        spacing: 7

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 7

                            StudioChip {
                                text: (studio.apiLastError && studio.apiLastError.code) ? String(studio.apiLastError.code) : "API_ERROR"
                                tone: "red"
                                monospace: true
                                implicitHeight: 22
                            }

                            Text {
                                Layout.fillWidth: true
                                text: (studio.apiLastError && studio.apiLastError.url)
                                      ? String(studio.apiLastError.url)
                                      : "Chẩn đoán lỗi API"
                                color: studio.palette.text
                                font.family: studio.monoFont; font.pixelSize: 10; font.weight: Font.Medium
                                elide: Text.ElideMiddle
                            }

                            StudioButton {
                                objectName: "copyApiDiagnosticBtn"
                                text: "Sao chép"
                                iconName: "copy"
                                variant: "secondary"
                                tooltipText: "Sao chép chẩn đoán (đã ẩn toàn bộ bí mật)"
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
                        }

                        Text {
                            visible: Boolean(studio.apiLastError && studio.apiLastError.hint)
                            Layout.fillWidth: true
                            text: String((studio.apiLastError && studio.apiLastError.hint) || "")
                            color: studio.palette.textSecondary
                            font.family: studio.sansFont; font.pixelSize: 11
                            wrapMode: Text.Wrap
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: Math.max(72, diagTextArea.implicitHeight + 6)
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
                                padding: 6
                                background: Item {}
                            }
                        }
                    }
                }

                // Giới hạn Token & Ngân sách tổng
                Rectangle {
                    id: tokenBudgetSection
                    objectName: "tokenBudgetSection"
                    Layout.fillWidth: true
                    implicitHeight: budCol.implicitHeight + 20
                    radius: DesignTokens.rLg
                    color: studio.palette.surfaceRaised
                    border.width: 1
                    border.color: studio.palette.border

                    ColumnLayout {
                        id: budCol
                        anchors.fill: parent
                        anchors.margins: 10
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            Text { text: "Giới hạn Token & Ngân sách"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold }
                            StudioHelpTip {
                                title: "Phân biệt 2 mức giới hạn Token"
                                text: "• Token đầu ra tối đa mỗi lượt gọi (max_tokens): giới hạn cho 1 lần gọi API (gồm suy luận reasoning + nội dung). Mặc định 16.384 cho model reasoning, trần tối đa 65.536.\n• Ngân sách tổng: tổng giới hạn token (đầu vào + đầu ra) cộng dồn cho cả lượt chạy nhiều bước. Mặc định 1.000.000 token (nhập 0 = không giới hạn)."
                                iconSize: 12
                                popupWidth: 340
                            }
                            Item { Layout.fillWidth: true }
                            StudioChip {
                                text: "Trần đầu ra: 65.536"
                                monospace: true
                                tone: "neutral"
                                implicitHeight: 20
                            }
                        }

                        GridLayout {
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: 12
                            rowSpacing: 4

                            RowLayout {
                                spacing: 4
                                Text {
                                    text: "Token đầu ra tối đa mỗi lượt gọi"
                                    color: studio.palette.textSecondary
                                    font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                                }
                                StudioHelpTip {
                                    text: "Tham số max_tokens gửi lên API cho mỗi lượt gọi (gồm cả token suy luận reasoning). Mặc định 16.384, tối đa 65.536."
                                    iconSize: 11
                                }
                            }

                            RowLayout {
                                spacing: 4
                                Text {
                                    text: "Ngân sách tổng"
                                    color: studio.palette.textSecondary
                                    font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium
                                }
                                StudioHelpTip {
                                    text: "Tổng giới hạn token vào + ra cho cả lượt chạy pipeline qua nhiều bước. Mặc định 1.000.000 token (0 = không giới hạn)."
                                    iconSize: 11
                                }
                            }

                            StudioTextField {
                                id: maxTokensIn
                                objectName: "apiMaxTokensField"
                                Layout.fillWidth: true; monospace: true; fontSize: 11
                                text: String(studio.appConfig.max_tokens || 16384)
                                placeholderText: "16384 (tối đa 65536)"
                            }

                            RowLayout {
                                Layout.fillWidth: true; spacing: 8
                                StudioTextField {
                                    id: budgetCapIn
                                    objectName: "apiTotalBudgetField"
                                    Layout.fillWidth: true; monospace: true; fontSize: 11
                                    text: String(studio.budgetConfig.total_budget_tokens !== undefined ? studio.budgetConfig.total_budget_tokens : 1000000)
                                    placeholderText: "1000000 (0 = không giới hạn)"
                                }
                                StudioButton {
                                    objectName: "saveTokenBudgetBtn"
                                    text: "Lưu"; iconName: "save"; variant: "secondary"; implicitHeight: 34; fontSize: 11; iconSize: 12
                                    onClicked: {
                                        var mt = parseInt(maxTokensIn.text) || studio.appConfig.max_tokens || 16384
                                        var parsedBud = parseInt(budgetCapIn.text)
                                        var tb = isNaN(parsedBud) ? 1000000 : Math.max(0, parsedBud)
                                        studio.saveFullApiConfig(dlg.buildApiPayloadJson())
                                        studio.saveBudgetConfig(JSON.stringify({ total_budget_tokens: tb, max_output_tokens: mt }))
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // ==================== TAB 3: DỊCH & DIFF ====================
        RowLayout {
            visible: dlg.activeSection === 3
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.margins: 14; spacing: 14

            ColumnLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 8
                RowLayout {
                    spacing: 5
                    Text { text: "Ngôn ngữ"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 12; font.weight: Font.DemiBold }
                    StudioHelpTip { text: "Mã ngôn ngữ nguồn / đích (vd: auto, vi, en, ja, zh, ko)."; iconSize: 12 }
                }
                RowLayout {
                    Layout.fillWidth: true; spacing: 6
                    StudioTextField { id: srcLangIn; Layout.fillWidth: true; implicitHeight: 30; monospace: true; fontSize: 11; text: (studio.currentProject.report_meta && studio.currentProject.report_meta.translate_source_lang) || "auto"; placeholderText: "Nguồn (auto)" }
                    StudioTextField { id: tgtLangIn; Layout.fillWidth: true; implicitHeight: 30; monospace: true; fontSize: 11; text: (studio.currentProject.report_meta && studio.currentProject.report_meta.translate_target_lang) || "en"; placeholderText: "Đích (en)" }
                    StudioButton { text: "Áp mã"; variant: "secondary"; implicitHeight: 30; fontSize: 11; onClicked: studio.setTranslateLanguages(srcLangIn.text, tgtLangIn.text) }
                }

                RowLayout {
                    spacing: 5
                    Text { text: "Glossary"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                    StudioHelpTip { text: "Mỗi dòng 1 cặp: Thuật ngữ gốc = Bản dịch"; iconSize: 12 }
                }
                Rectangle {
                    Layout.fillWidth: true; Layout.preferredHeight: 120; radius: DesignTokens.rMd
                    color: studio.palette.bg; border.width: 1; border.color: studio.palette.border
                    TextArea {
                        id: glossaryArea; anchors.fill: parent; padding: 8
                        text: studio.glossaryText
                        placeholderText: "Phế phẩm = Scrap\nDừng máy = Downtime"
                        color: studio.palette.text; placeholderTextColor: studio.palette.textMuted
                        font.family: studio.monoFont; font.pixelSize: 11; wrapMode: TextArea.Wrap; background: Item {}
                    }
                }

                RowLayout {
                    spacing: 5
                    Text { text: "Không dịch"; color: studio.palette.textSecondary; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Medium }
                    StudioHelpTip { text: "Mỗi dòng 1 mã hoặc thuật ngữ giữ nguyên khi dịch."; iconSize: 12 }
                }
                Rectangle {
                    Layout.fillWidth: true; Layout.preferredHeight: 88; radius: DesignTokens.rMd
                    color: studio.palette.bg; border.width: 1; border.color: studio.palette.border
                    TextArea {
                        id: dntArea; anchors.fill: parent; padding: 8
                        text: studio.doNotTranslateText
                        placeholderText: "OEE\nCNC-04\nCAPA"
                        color: studio.palette.text; placeholderTextColor: studio.palette.textMuted
                        font.family: studio.monoFont; font.pixelSize: 11; wrapMode: TextArea.Wrap; background: Item {}
                    }
                }

                StudioButton {
                    text: "Lưu"; iconName: "save"; variant: "primary"
                    implicitHeight: 30; fontSize: 11
                    onClicked: studio.saveGlossaryConfig(glossaryArea.text, dntArea.text, true)
                }
                Item { Layout.fillHeight: true }
            }

            Rectangle { Layout.fillHeight: true; width: 1; color: studio.palette.borderSubtle }

            ColumnLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 8
                RowLayout {
                    Layout.fillWidth: true; spacing: 6
                    Text { text: "Diff slide"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 12; font.weight: Font.DemiBold; Layout.fillWidth: true }
                    StudioButton { text: "Duyệt hết"; variant: "success"; implicitHeight: 26; fontSize: 10; horizontalPadding: 8; onClicked: studio.decideAllSlideDiffs("accept") }
                    StudioButton { text: "Giữ cũ"; variant: "secondary"; implicitHeight: 26; fontSize: 10; horizontalPadding: 8; onClicked: studio.decideAllSlideDiffs("reject") }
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
