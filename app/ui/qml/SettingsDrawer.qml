import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

// Hộp thoại Cài đặt 2026: Kỹ năng .md (Agent Skills) | Style & Theme | API & Token | Dịch, Diff & Phiên bản
Dialog {
    id: dlg
    title: ""
    modal: true
    width: Math.min(880, parent ? parent.width - 44 : 880)
    height: Math.min(640, parent ? parent.height - 44 : 640)
    anchors.centerIn: parent
    padding: 0

    property int activeSection: 0 // 0=Skills, 1=Style/Theme, 2=API/Budget, 3=Translate/Diff
    property string editingSkillId: ""
    property string similarityMode: "inspired"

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
        id: styleRefFilesDlg
        title: "Chọn ảnh mẫu hoặc PPTX mẫu phong cách"
        fileMode: FileDialog.OpenFiles
        nameFilters: ["Ảnh & PPTX mẫu (*.png *.jpg *.jpeg *.webp *.pptx)"]
        onAccepted: studio.analyzeStyleReferenceFiles(selectedFiles, dlg.similarityMode)
    }

    FileDialog {
        id: exportThemeJsonDlg
        title: "Xuất theme.json"
        fileMode: FileDialog.SaveFile
        defaultSuffix: "json"
        nameFilters: ["Theme JSON (*.json)"]
        onAccepted: studio.exportCurrentThemeJsonTo(selectedFile)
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

        // ==================== TAB 1: STYLE REFERENCE & THEME GALLERY (SPEC 16) ====================
        Flickable {
            visible: dlg.activeSection === 1
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: width; contentHeight: stCol.implicitHeight + 28; clip: true
            ScrollBar.vertical: StudioScrollBar {}

            ColumnLayout {
                id: stCol
                width: parent.width - 28; x: 14; y: 14; spacing: 14

                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 2
                        Text { text: "Style Reference (Ảnh / PPTX mẫu)"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.DemiBold }
                        Text { text: "Trích bảng màu bằng Pillow (0 token) hoặc Vision nếu API hỗ trợ"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11 }
                    }
                    StudioDropdown {
                        implicitWidth: 142; compact: true
                        model: [{ v: "strict", label: "Giống chặt" }, { v: "inspired", label: "Lấy cảm hứng" }, { v: "colors_only", label: "Chỉ lấy màu" }]
                        textRole: "label"
                        currentIndex: dlg.similarityMode === "strict" ? 0 : (dlg.similarityMode === "colors_only" ? 2 : 1)
                        onActivated: function(idx) {
                            var vals = ["strict", "inspired", "colors_only"]
                            dlg.similarityMode = vals[idx] || "inspired"
                        }
                    }
                    StudioButton {
                        text: "Chọn ảnh / PPTX"; iconName: "image"; variant: "primary"
                        implicitHeight: 30; fontSize: 11; iconSize: 13
                        onClicked: styleRefFilesDlg.open()
                    }
                    StudioButton {
                        text: "Nhập JSON"; variant: "secondary"
                        implicitHeight: 30; fontSize: 11; horizontalPadding: 10
                        onClicked: importThemeJsonDlg.open()
                    }
                    StudioButton {
                        text: "Xuất JSON"; variant: "secondary"
                        implicitHeight: 30; fontSize: 11; horizontalPadding: 10
                        onClicked: exportThemeJsonDlg.open()
                    }
                }

                // Preview kết quả trích xuất Style Reference
                Rectangle {
                    visible: Boolean(studio.extractedStyle && studio.extractedStyle.theme)
                    Layout.fillWidth: true; implicitHeight: 122; radius: DesignTokens.rMd
                    color: studio.palette.surfaceRaised; border.width: 1; border.color: studio.palette.accentBorder
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 10; spacing: 12
                        ThemePreviewCard {
                            Layout.preferredWidth: 175
                            themeData: (studio.extractedStyle && studio.extractedStyle.theme) || ({})
                            selected: true
                        }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 6
                            Text { text: (studio.extractedStyle.theme && studio.extractedStyle.theme.name) || ""; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 12; font.weight: Font.DemiBold }
                            Text { text: studio.extractedStyle.vision_notice || ""; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 11; elide: Text.ElideRight; Layout.fillWidth: true }
                            RowLayout {
                                Layout.fillWidth: true; spacing: 6
                                StudioTextField {
                                    implicitWidth: 88; implicitHeight: 28; monospace: true; fontSize: 10
                                    text: (studio.extractedStyle.theme && studio.extractedStyle.theme.bg_color) || ""
                                    placeholderText: "Nền #HEX"
                                    onEditingFinished: studio.updateExtractedStyleField("bg_color", text)
                                }
                                StudioTextField {
                                    implicitWidth: 88; implicitHeight: 28; monospace: true; fontSize: 10
                                    text: (studio.extractedStyle.theme && studio.extractedStyle.theme.accent_color) || ""
                                    placeholderText: "Nhấn #HEX"
                                    onEditingFinished: studio.updateExtractedStyleField("accent_color", text)
                                }
                                StudioTextField {
                                    Layout.fillWidth: true; implicitHeight: 28; fontSize: 11
                                    text: (studio.extractedStyle.theme && studio.extractedStyle.theme.font_family) || ""
                                    placeholderText: "Font"
                                    onEditingFinished: studio.updateExtractedStyleField("font_family", text)
                                }
                                StudioButton { text: "Áp dụng"; variant: "primary"; implicitHeight: 28; fontSize: 11; onClicked: studio.applyExtractedStyle() }
                                StudioButton { text: "Lưu"; variant: "secondary"; implicitHeight: 28; fontSize: 11; onClicked: studio.saveExtractedStyleAsTheme() }
                            }
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true; spacing: 8
                    Text { text: "6 THEME CÔNG NGHIỆP CHUẨN WCAG"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold; font.letterSpacing: 0.9 }
                    GridLayout {
                        Layout.fillWidth: true; columns: 3; columnSpacing: 10; rowSpacing: 10
                        Repeater {
                            model: studio.themesList
                            ThemePreviewCard {
                                Layout.fillWidth: true
                                themeData: modelData
                                selected: studio.activeSlideTheme.id === modelData.id
                                onClicked: studio.selectTheme(modelData.id)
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
