import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

// Hộp thoại Cài đặt nâng cao gọn gàng: Kỹ năng .md | Style & Theme | API & Token | Dịch, Diff & Phiên bản
Dialog {
    id: dlg
    title: ""
    modal: true
    width: Math.min(820, parent ? parent.width - 48 : 820)
    height: Math.min(620, parent ? parent.height - 48 : 620)
    anchors.centerIn: parent
    padding: 0

    property int activeSection: 0 // 0=Skills, 1=Style/Theme, 2=API/Budget, 3=Translate/Diff/Versions
    property string editingSkillId: ""
    onEditingSkillIdChanged: {
        if (editingSkillId && skillEditorArea) {
            skillEditorArea.text = studio.getSkillRawMarkdown(editingSkillId)
        }
    }

    background: Rectangle {
        radius: 8
        color: studio.palette.surface
        border.width: 1
        border.color: studio.palette.borderStrong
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
        onAccepted: studio.analyzeStyleReferenceFiles(selectedFiles, simCombo.currentValue || "inspired")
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

        // Header hộp thoại
        Rectangle {
            Layout.fillWidth: true; height: 46
            color: studio.palette.surfaceAlt
            radius: 8
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 14; anchors.rightMargin: 10; spacing: 8
                IconGlyph { name: "settings"; width: 15; height: 15; strokeColor: studio.palette.accent }
                Text {
                    text: "Cài đặt, Kỹ năng & Nâng cao"
                    color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 13; font.weight: Font.Bold
                }
                Item { Layout.fillWidth: true }
                Repeater {
                    model: ["Kỹ năng .md", "Style & Theme", "API & Token", "Dịch / Diff"]
                    Rectangle {
                        height: 26; radius: 4
                        implicitWidth: sLbl.implicitWidth + 18
                        color: dlg.activeSection === index ? studio.palette.accent : "transparent"
                        Text {
                            id: sLbl; anchors.centerIn: parent; text: modelData
                            color: dlg.activeSection === index ? "#111418" : studio.palette.textMuted
                            font.family: studio.sansFont; font.pixelSize: 11; font.weight: dlg.activeSection === index ? Font.Bold : Font.Normal
                        }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: dlg.activeSection = index }
                    }
                }
                Button {
                    implicitWidth: 26; implicitHeight: 26
                    background: Rectangle { radius: 4; color: parent.hovered ? studio.palette.surfaceHover : "transparent" }
                    contentItem: IconGlyph { anchors.centerIn: parent; name: "x"; width: 14; height: 14; strokeColor: studio.palette.textMuted }
                    onClicked: dlg.close()
                }
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.border }

        // ==================== TAB 0: AGENT SKILLS .MD MANAGER (SPEC 20) ====================
        RowLayout {
            visible: dlg.activeSection === 0
            Layout.fillWidth: true; Layout.fillHeight: true; Layout.margins: 12; spacing: 10

            ColumnLayout {
                Layout.preferredWidth: 310; Layout.fillHeight: true; spacing: 8
                RowLayout {
                    Layout.fillWidth: true
                    Text { text: "Kỹ năng .md (Agent Skills)"; color: studio.palette.text; font.pixelSize: 12; font.weight: Font.Bold }
                    Item { Layout.fillWidth: true }
                    Button {
                        implicitHeight: 26; text: "+ Import .md"
                        background: Rectangle { radius: 4; color: studio.palette.accent }
                        contentItem: Text { text: parent.text; color: "#111418"; font.pixelSize: 10; font.weight: Font.Bold; leftPadding: 8; rightPadding: 8; verticalAlignment: Text.AlignVCenter }
                        onClicked: importSkillDlg.open()
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: "Chỉ dẫn văn bản cho AI (không chạy code). Progressive disclosure: nạp thân chỉ khi bước dùng."
                    color: studio.palette.textMuted; font.pixelSize: 10; wrapMode: Text.WordWrap
                }
                ListView {
                    Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 5
                    model: studio.skillsList
                    delegate: Rectangle {
                        width: ListView.view.width; height: 62; radius: 5
                        property bool sel: dlg.editingSkillId === modelData.id
                        color: sel ? studio.palette.accentSoft : studio.palette.surfaceAlt
                        border.width: 1; border.color: sel ? studio.palette.accent : studio.palette.border
                        RowLayout {
                            anchors.fill: parent; anchors.margins: 7; spacing: 6
                            CheckBox {
                                checked: Boolean(modelData.enabled)
                                onClicked: studio.toggleSkillEnabled(modelData.id, checked)
                            }
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 2
                                RowLayout {
                                    Text { Layout.fillWidth: true; text: modelData.name || modelData.filename; color: studio.palette.text; font.pixelSize: 11; font.weight: Font.DemiBold; elide: Text.ElideRight }
                                    Text { text: "~" + (modelData.estimated_tokens || 0) + "t"; color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9 }
                                }
                                RowLayout {
                                    spacing: 5
                                    Text { text: modelData.source_label || ""; color: modelData.source === "user" ? studio.palette.accent : studio.palette.textMuted; font.pixelSize: 9 }
                                    Text { text: "· " + (modelData.steps || []).join(","); color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9; elide: Text.ElideRight; Layout.fillWidth: true }
                                    Text {
                                        visible: (modelData.errors && modelData.errors.length > 0) || (modelData.warnings && modelData.warnings.length > 0)
                                        text: (modelData.errors && modelData.errors.length > 0) ? "LỖI" : "CẢNH BÁO"
                                        color: (modelData.errors && modelData.errors.length > 0) ? studio.palette.ragRed : studio.palette.ragAmber
                                        font.family: studio.monoFont; font.pixelSize: 8; font.weight: Font.Bold
                                    }
                                    Text { text: "P" + (modelData.priority || 50); color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 9 }
                                }
                            }
                        }
                        MouseArea {
                            anchors.fill: parent; anchors.leftMargin: 32; cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                dlg.editingSkillId = modelData.id
                                skillEditorArea.text = studio.getSkillRawMarkdown(modelData.id)
                            }
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 6
                RowLayout {
                    Layout.fillWidth: true; spacing: 6
                    Text { text: dlg.editingSkillId ? ("Đang sửa: " + dlg.editingSkillId) : "Chọn 1 skill để xem / sửa"; color: studio.palette.text; font.pixelSize: 11; font.weight: Font.Bold; Layout.fillWidth: true; elide: Text.ElideRight }
                    Button {
                        enabled: dlg.editingSkillId.length > 0; implicitHeight: 24; text: "Nhân bản"
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                        contentItem: Text { text: parent.text; color: studio.palette.text; font.pixelSize: 10; leftPadding: 8; rightPadding: 8; verticalAlignment: Text.AlignVCenter }
                        onClicked: studio.duplicateSkillById(dlg.editingSkillId)
                    }
                    Button {
                        enabled: dlg.editingSkillId.length > 0; implicitHeight: 24; text: "Xuất .md"
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                        contentItem: Text { text: parent.text; color: studio.palette.text; font.pixelSize: 10; leftPadding: 8; rightPadding: 8; verticalAlignment: Text.AlignVCenter }
                        onClicked: exportSkillDlg.open()
                    }
                    Button {
                        enabled: dlg.editingSkillId.indexOf("user_") === 0; implicitHeight: 24; text: "Xóa"
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.ragRed }
                        contentItem: Text { text: parent.text; color: studio.palette.ragRed; font.pixelSize: 10; leftPadding: 8; rightPadding: 8; verticalAlignment: Text.AlignVCenter }
                        onClicked: { studio.deleteUserSkillById(dlg.editingSkillId); dlg.editingSkillId = ""; skillEditorArea.text = "" }
                    }
                    Button {
                        enabled: dlg.editingSkillId.length > 0; implicitHeight: 24; text: "Lưu"
                        background: Rectangle { radius: 4; color: studio.palette.accent }
                        contentItem: Text { text: parent.text; color: "#111418"; font.pixelSize: 10; font.weight: Font.Bold; leftPadding: 10; rightPadding: 10; verticalAlignment: Text.AlignVCenter }
                        onClicked: studio.saveEditedSkill(dlg.editingSkillId, skillEditorArea.text)
                    }
                }
                ScrollView {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    TextArea {
                        id: skillEditorArea
                        color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 10; wrapMode: TextArea.Wrap
                        background: Rectangle { radius: 5; color: studio.palette.bg; border.width: 1; border.color: studio.palette.border }
                    }
                }
            }
        }

        // ==================== TAB 1: STYLE REFERENCE & THEME GALLERY (SPEC 16) ====================
        Flickable {
            visible: dlg.activeSection === 1
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: width; contentHeight: stCol.implicitHeight + 24; clip: true
            ColumnLayout {
                id: stCol; width: parent.width - 24; x: 12; y: 12; spacing: 10

                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    Text { text: "Style Reference (Ảnh / PPTX mẫu)"; color: studio.palette.text; font.pixelSize: 12; font.weight: Font.Bold }
                    Item { Layout.fillWidth: true }
                    ComboBox {
                        id: simCombo; implicitWidth: 135; implicitHeight: 26
                        model: [{ v: "strict", l: "Giống chặt" }, { v: "inspired", l: "Lấy cảm hứng" }, { v: "colors_only", l: "Chỉ lấy màu" }]
                        textRole: "l"; valueRole: "v"; currentIndex: 1
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                        contentItem: Text { leftPadding: 8; text: simCombo.displayText; color: studio.palette.text; font.pixelSize: 10; verticalAlignment: Text.AlignVCenter }
                    }
                    Button {
                        implicitHeight: 26; text: "Chọn ảnh / PPTX mẫu"
                        background: Rectangle { radius: 4; color: studio.palette.accent }
                        contentItem: Text { text: parent.text; color: "#111418"; font.pixelSize: 10; font.weight: Font.Bold; leftPadding: 10; rightPadding: 10; verticalAlignment: Text.AlignVCenter }
                        onClicked: styleRefFilesDlg.open()
                    }
                    Button {
                        implicitHeight: 26; text: "Nhập theme.json"
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                        contentItem: Text { text: parent.text; color: studio.palette.text; font.pixelSize: 10; leftPadding: 8; rightPadding: 8; verticalAlignment: Text.AlignVCenter }
                        onClicked: importThemeJsonDlg.open()
                    }
                    Button {
                        implicitHeight: 26; text: "Xuất theme.json"
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                        contentItem: Text { text: parent.text; color: studio.palette.text; font.pixelSize: 10; leftPadding: 8; rightPadding: 8; verticalAlignment: Text.AlignVCenter }
                        onClicked: exportThemeJsonDlg.open()
                    }
                }

                // Preview & chỉnh tay kết quả trích xuất Style Reference (SPEC 16)
                Rectangle {
                    visible: Boolean(studio.extractedStyle && studio.extractedStyle.theme)
                    Layout.fillWidth: true; implicitHeight: 112; radius: 5
                    color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.accent
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 10; spacing: 6
                        RowLayout {
                            Layout.fillWidth: true; spacing: 10
                            ThemePreviewCard {
                                Layout.preferredWidth: 165
                                themeData: (studio.extractedStyle && studio.extractedStyle.theme) || ({})
                                selected: true
                            }
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 4
                                Text { text: (studio.extractedStyle.theme && studio.extractedStyle.theme.name) || ""; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Bold }
                                Text { text: studio.extractedStyle.vision_notice || ""; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; elide: Text.ElideRight; Layout.fillWidth: true }
                                RowLayout {
                                    Layout.fillWidth: true; spacing: 6
                                    TextField {
                                        implicitWidth: 82; implicitHeight: 24
                                        text: (studio.extractedStyle.theme && studio.extractedStyle.theme.bg_color) || ""
                                        placeholderText: "Nền #HEX"
                                        color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 9
                                        background: Rectangle { radius: 3; color: studio.palette.surface; border.width: 1; border.color: studio.palette.border }
                                        onEditingFinished: studio.updateExtractedStyleField("bg_color", text)
                                    }
                                    TextField {
                                        implicitWidth: 82; implicitHeight: 24
                                        text: (studio.extractedStyle.theme && studio.extractedStyle.theme.accent_color) || ""
                                        placeholderText: "Nhấn #HEX"
                                        color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 9
                                        background: Rectangle { radius: 3; color: studio.palette.surface; border.width: 1; border.color: studio.palette.border }
                                        onEditingFinished: studio.updateExtractedStyleField("accent_color", text)
                                    }
                                    TextField {
                                        Layout.fillWidth: true; implicitHeight: 24
                                        text: (studio.extractedStyle.theme && studio.extractedStyle.theme.font_family) || ""
                                        placeholderText: "Font"
                                        color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 9
                                        background: Rectangle { radius: 3; color: studio.palette.surface; border.width: 1; border.color: studio.palette.border }
                                        onEditingFinished: studio.updateExtractedStyleField("font_family", text)
                                    }
                                    Button {
                                        implicitHeight: 24; text: "Áp phong cách"
                                        background: Rectangle { radius: 4; color: studio.palette.accent }
                                        contentItem: Text { text: parent.text; color: "#111418"; font.pixelSize: 10; font.weight: Font.Bold; leftPadding: 8; rightPadding: 8; verticalAlignment: Text.AlignVCenter }
                                        onClicked: studio.applyExtractedStyle()
                                    }
                                    Button {
                                        implicitHeight: 24; text: "Lưu Theme"
                                        background: Rectangle { radius: 4; color: studio.palette.surface; border.width: 1; border.color: studio.palette.border }
                                        contentItem: Text { text: parent.text; color: studio.palette.text; font.pixelSize: 10; leftPadding: 8; rightPadding: 8; verticalAlignment: Text.AlignVCenter }
                                        onClicked: studio.saveExtractedStyleAsTheme()
                                    }
                                }
                            }
                        }
                    }
                }

                Text { text: "Thư viện Theme công nghiệp (bấm chọn)"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Bold }
                GridLayout {
                    Layout.fillWidth: true; columns: 3; columnSpacing: 8; rowSpacing: 8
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

                Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.border; Layout.topMargin: 4 }
                Text { text: "Thư viện Archetype / Bố cục (bấm để thêm slide mẫu)"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Bold }
                GridLayout {
                    Layout.fillWidth: true; columns: 4; columnSpacing: 7; rowSpacing: 7
                    Repeater {
                        model: studio.archetypesList
                        Rectangle {
                            Layout.fillWidth: true; implicitHeight: 54; radius: 5
                            property bool isCurrent: studio.selectedSlide.layout === modelData.layout
                            color: isCurrent ? studio.palette.accentSoft : studio.palette.surfaceAlt
                            border.width: 1; border.color: isCurrent ? studio.palette.accent : studio.palette.border
                            ColumnLayout {
                                anchors.fill: parent; anchors.margins: 7; spacing: 2
                                RowLayout {
                                    Layout.fillWidth: true
                                    Text { text: modelData.label || ""; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.DemiBold; Layout.fillWidth: true; elide: Text.ElideRight }
                                    Text { text: modelData.layout || ""; color: studio.palette.accent; font.family: studio.monoFont; font.pixelSize: 8 }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: (modelData.variants || []).join(" · ")
                                    color: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 8; elide: Text.ElideRight
                                }
                            }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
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

        // ==================== TAB 2: API, MODEL ROUTING & NGÂN SÁCH ====================
        Flickable {
            visible: dlg.activeSection === 2
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: width; contentHeight: apiCol.implicitHeight + 24; clip: true
            ColumnLayout {
                id: apiCol; width: parent.width - 24; x: 12; y: 12; spacing: 8

                Text { text: "Kết nối OpenAI-Compatible & Model Routing"; color: studio.palette.text; font.pixelSize: 12; font.weight: Font.Bold }
                GridLayout {
                    Layout.fillWidth: true; columns: 2; columnSpacing: 10; rowSpacing: 6
                    Text { text: "Base URL"; color: studio.palette.textMuted; font.pixelSize: 10 }
                    Text { text: "API Key (lưu ngoài repo, chmod 600)"; color: studio.palette.textMuted; font.pixelSize: 10 }
                    TextField {
                        id: baseUrlIn; Layout.fillWidth: true; implicitHeight: 28; text: studio.appConfig.base_url || ""
                        color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 10
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                    }
                    TextField {
                        id: keyIn; Layout.fillWidth: true; implicitHeight: 28; echoMode: TextInput.Password
                        placeholderText: studio.appConfig.has_api_key ? studio.appConfig.api_key_masked : "sk-..."
                        color: studio.palette.text; placeholderTextColor: studio.palette.textMuted; font.pixelSize: 10
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                    }
                    Text { text: "Model chính (mặc định: qwen3.8-flash)"; color: studio.palette.textMuted; font.pixelSize: 10 }
                    Text { text: "Model phụ giá rẻ (tùy chọn — routing)"; color: studio.palette.textMuted; font.pixelSize: 10 }
                    TextField {
                        id: modelIn; Layout.fillWidth: true; implicitHeight: 28; text: studio.appConfig.model || "qwen3.8-flash"
                        color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 10
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                    }
                    TextField {
                        id: cheapModelIn; Layout.fillWidth: true; implicitHeight: 28; text: studio.appConfig.cheap_model || ""
                        placeholderText: "VD: qwen-turbo (trống = dùng model chính)"
                        color: studio.palette.text; placeholderTextColor: studio.palette.textMuted; font.family: studio.monoFont; font.pixelSize: 10
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    Button {
                        implicitHeight: 28; text: "Lưu API"
                        background: Rectangle { radius: 4; color: studio.palette.accent }
                        contentItem: Text { text: parent.text; color: "#111418"; font.pixelSize: 11; font.weight: Font.Bold; leftPadding: 12; rightPadding: 12; verticalAlignment: Text.AlignVCenter }
                        onClicked: studio.saveApiConfigEx(baseUrlIn.text, keyIn.text, modelIn.text, cheapModelIn.text, studio.appConfig.temperature || 0.25, studio.appConfig.max_tokens || 4096)
                    }
                    Button {
                        implicitHeight: 28; text: "Test kết nối"
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                        contentItem: Text { text: parent.text; color: studio.palette.text; font.pixelSize: 10; leftPadding: 10; rightPadding: 10; verticalAlignment: Text.AlignVCenter }
                        onClicked: studio.testApiConnection()
                    }
                    Button {
                        implicitHeight: 28; text: "Tải danh sách model"
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                        contentItem: Text { text: parent.text; color: studio.palette.text; font.pixelSize: 10; leftPadding: 10; rightPadding: 10; verticalAlignment: Text.AlignVCenter }
                        onClicked: studio.fetchModels()
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: studio.palette.border }
                Text { text: "Ngân sách Token & Chế độ tối ưu / sáng tạo"; color: studio.palette.text; font.pixelSize: 12; font.weight: Font.Bold }
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    TextField {
                        id: budgetCapIn; Layout.fillWidth: true; implicitHeight: 28
                        text: String(studio.budgetConfig.total_budget_tokens || 0)
                        placeholderText: "Trần tổng token (0 = không giới hạn)"
                        color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 10
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                    }
                    Button {
                        implicitHeight: 28; text: "Lưu ngân sách"
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                        contentItem: Text { text: parent.text; color: studio.palette.text; font.pixelSize: 10; leftPadding: 10; rightPadding: 10; verticalAlignment: Text.AlignVCenter }
                        onClicked: studio.saveBudgetConfig(JSON.stringify({ total_budget_tokens: parseInt(budgetCapIn.text) || 0, max_output_tokens: studio.appConfig.max_tokens || 4096 }))
                    }
                }
            }
        }

        // ==================== TAB 3: GLOSSARY, DIFF ACCEPT/REJECT & PHIÊN BẢN ====================
        RowLayout {
            visible: dlg.activeSection === 3
            Layout.fillWidth: true; Layout.fillHeight: true; Layout.margins: 12; spacing: 10

            ColumnLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 6
                Text { text: "Ngôn ngữ nguồn / đích (nhập mã tùy ý, VD: auto, vi, en, th, pt)"; color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 11; font.weight: Font.Bold }
                RowLayout {
                    Layout.fillWidth: true; spacing: 6
                    TextField {
                        id: srcLangIn; Layout.fillWidth: true; implicitHeight: 26
                        text: (studio.currentProject.report_meta && studio.currentProject.report_meta.translate_source_lang) || "auto"
                        placeholderText: "Nguồn: auto / vi / en"
                        color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 10
                        background: Rectangle { radius: 4; color: studio.palette.bg; border.width: 1; border.color: studio.palette.border }
                    }
                    TextField {
                        id: tgtLangIn; Layout.fillWidth: true; implicitHeight: 26
                        text: (studio.currentProject.report_meta && studio.currentProject.report_meta.translate_target_lang) || "en"
                        placeholderText: "Đích: en / vi / ja / ..."
                        color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 10
                        background: Rectangle { radius: 4; color: studio.palette.bg; border.width: 1; border.color: studio.palette.border }
                    }
                    Button {
                        implicitHeight: 26; text: "Áp mã"
                        background: Rectangle { radius: 4; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                        contentItem: Text { text: parent.text; color: studio.palette.text; font.pixelSize: 10; leftPadding: 8; rightPadding: 8; verticalAlignment: Text.AlignVCenter }
                        onClicked: studio.setTranslateLanguages(srcLangIn.text, tgtLangIn.text)
                    }
                }
                Text { text: "Glossary Dịch (mỗi dòng: Thuật ngữ gốc = Bản dịch)"; color: studio.palette.text; font.pixelSize: 11; font.weight: Font.Bold }
                TextArea {
                    id: glossaryArea; Layout.fillWidth: true; Layout.preferredHeight: 110
                    placeholderText: "Phế phẩm = Scrap\nDừng máy ngoài kế hoạch = Unplanned Downtime"
                    color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 10; wrapMode: TextArea.Wrap
                    background: Rectangle { radius: 4; color: studio.palette.bg; border.width: 1; border.color: studio.palette.border }
                }
                Text { text: "Danh sách KHÔNG DỊCH (mỗi dòng 1 cụm)"; color: studio.palette.text; font.pixelSize: 11; font.weight: Font.Bold }
                TextArea {
                    id: dntArea; Layout.fillWidth: true; Layout.preferredHeight: 80
                    placeholderText: "OEE\nCNC-04\nCAPA"
                    color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 10; wrapMode: TextArea.Wrap
                    background: Rectangle { radius: 4; color: studio.palette.bg; border.width: 1; border.color: studio.palette.border }
                }
                Button {
                    implicitHeight: 26; text: "Lưu Glossary & Không dịch"
                    background: Rectangle { radius: 4; color: studio.palette.accent }
                    contentItem: Text { text: parent.text; color: "#111418"; font.pixelSize: 10; font.weight: Font.Bold; leftPadding: 10; rightPadding: 10; verticalAlignment: Text.AlignVCenter }
                    onClicked: studio.saveGlossaryConfig(glossaryArea.text, dntArea.text, true)
                }
                Item { Layout.fillHeight: true }
            }

            ColumnLayout {
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 6
                RowLayout {
                    Layout.fillWidth: true
                    Text { text: "Diff từng slide (Accept / Reject)"; color: studio.palette.text; font.pixelSize: 11; font.weight: Font.Bold; Layout.fillWidth: true }
                    Button {
                        implicitHeight: 22; text: "Chấp nhận hết"
                        background: Rectangle { radius: 3; color: studio.palette.ragGreen }
                        contentItem: Text { text: parent.text; color: "#FFF"; font.pixelSize: 9; font.weight: Font.Bold; leftPadding: 6; rightPadding: 6; verticalAlignment: Text.AlignVCenter }
                        onClicked: studio.decideAllSlideDiffs("accept")
                    }
                    Button {
                        implicitHeight: 22; text: "Giữ bản cũ"
                        background: Rectangle { radius: 3; color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border }
                        contentItem: Text { text: parent.text; color: studio.palette.text; font.pixelSize: 9; leftPadding: 6; rightPadding: 6; verticalAlignment: Text.AlignVCenter }
                        onClicked: studio.decideAllSlideDiffs("reject")
                    }
                }
                ListView {
                    Layout.fillWidth: true; Layout.fillHeight: true; clip: true; spacing: 4
                    model: studio.liveDiff
                    delegate: Rectangle {
                        width: ListView.view.width; height: 34; radius: 4
                        color: studio.palette.surfaceAlt; border.width: 1; border.color: studio.palette.border
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 8; anchors.rightMargin: 6; spacing: 6
                            Text { Layout.fillWidth: true; text: modelData.summary || ""; color: studio.palette.text; font.pixelSize: 10; elide: Text.ElideRight }
                            Button {
                                implicitHeight: 22; text: "Accept"
                                background: Rectangle { radius: 3; color: studio.diffDecisions[String(modelData.slide_index)] !== "reject" ? studio.palette.ragGreen : studio.palette.surface }
                                contentItem: Text { text: parent.text; color: "#FFF"; font.pixelSize: 9; leftPadding: 6; rightPadding: 6; verticalAlignment: Text.AlignVCenter }
                                onClicked: studio.setSlideDiffDecision(modelData.slide_index, "accept")
                            }
                            Button {
                                implicitHeight: 22; text: "Reject"
                                background: Rectangle { radius: 3; color: studio.diffDecisions[String(modelData.slide_index)] === "reject" ? studio.palette.ragRed : studio.palette.surface; border.width: 1; border.color: studio.palette.border }
                                contentItem: Text { text: parent.text; color: studio.palette.text; font.pixelSize: 9; leftPadding: 6; rightPadding: 6; verticalAlignment: Text.AlignVCenter }
                                onClicked: studio.setSlideDiffDecision(modelData.slide_index, "reject")
                            }
                        }
                    }
                }
            }
        }
    }
}
