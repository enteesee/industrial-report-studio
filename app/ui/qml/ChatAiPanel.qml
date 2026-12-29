import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Chat AI gọn sạch: kiểm thử API streaming, token & thời lượng rút gọn, hướng dẫn trong (?)
Rectangle {
    id: chatPanel
    objectName: "chatAiPanel"
    color: studio.palette.bg

    signal requestOpenApiSettings()

    function formatDur(ms) {
        var v = Number(ms || 0)
        if (v <= 0) return ""
        if (v < 1000) return v + " ms"
        return (v / 1000.0).toFixed(1) + " s"
    }

    function formatTok(n) {
        var s = String(Math.max(0, Math.round(Number(n) || 0)))
        return s.replace(/\B(?=(\d{3})+(?!\d))/g, ".")
    }

    function submitPrompt() {
        var txt = chatInputArea.text.trim()
        if (txt.length === 0 || studio.isChatStreaming || studio.isChatStopping) return
        chatInputArea.text = ""
        studio.sendChatMessage(txt)
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        // ==================== HEADER CHAT AI GỌN ====================
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: hdrRow.implicitHeight + 14
            radius: DesignTokens.rMd
            color: studio.palette.surfaceRaised
            border.width: 1
            border.color: studio.palette.border

            RowLayout {
                id: hdrRow
                anchors.fill: parent
                anchors.margins: 7
                spacing: 8

                Rectangle {
                    width: 26; height: 26; radius: 7
                    color: studio.palette.accentSoft
                    border.width: 1; border.color: studio.palette.accentBorder
                    IconGlyph {
                        anchors.centerIn: parent
                        name: "chat"; width: 14; height: 14
                        strokeColor: studio.palette.accentFg
                    }
                }

                Text {
                    text: "Chat AI"
                    color: studio.palette.text
                    font.family: studio.sansFont
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }

                StudioChip {
                    text: studio.appConfig.model || "qwen3.8-flash"
                    monospace: true
                    tone: "accent"
                    implicitHeight: 20
                    tooltipText: "Model hiện tại · Reasoning: " + (studio.appConfig.reasoning_effort || "medium")
                }

                StudioHelpTip {
                    title: "Chat AI"
                    text: "Endpoint: " + (studio.chatEndpointSummary || studio.appConfig.base_url || "—")
                          + "\nReasoning: " + (studio.appConfig.reasoning_effort || "medium")
                          + "\nChỉ gửi tới Base URL đã cấu hình, không telemetry, tự ghi vào Nhật ký AI."
                }

                Item { Layout.fillWidth: true }

                StudioButton {
                    text: "API"
                    iconName: "settings"
                    variant: "secondary"
                    implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                    tooltipText: "Cài đặt API & Model"
                    onClicked: chatPanel.requestOpenApiSettings()
                }

                StudioButton {
                    objectName: "clearChatBtn"
                    text: "Xóa"
                    iconName: "trash"
                    variant: "secondary"
                    implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                    enabled: studio.chatMessages.length > 0
                    tooltipText: "Xóa lịch sử chat"
                    onClicked: studio.clearChatHistory()
                }
            }
        }

        // ==================== KHUNG HỘI THOẠI STREAMING ====================
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: DesignTokens.rMd
            color: studio.palette.surface
            border.width: 1
            border.color: studio.palette.border
            clip: true

            // Trạng thái trống gọn sạch + 3 gợi ý 1-3 từ
            ColumnLayout {
                visible: studio.chatMessages.length === 0
                anchors.centerIn: parent
                width: Math.min(420, parent.width - 48)
                spacing: 10

                IconGlyph {
                    Layout.alignment: Qt.AlignHCenter
                    name: "chat"; width: 24; height: 24
                    strokeColor: studio.palette.accentFg
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "Kiểm thử API"
                    color: studio.palette.text
                    font.family: studio.sansFont; font.pixelSize: 14; font.weight: Font.DemiBold
                }
                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    spacing: 6
                    Repeater {
                        model: [
                            { label: "Ping model", prompt: "Xin chào, xác nhận model và trả lời ngắn 1 câu." },
                            { label: "Công thức OEE", prompt: "Tóm tắt 3 chỉ số OEE (A, P, Q) cho báo cáo xưởng." },
                            { label: "JSON mẫu", prompt: "Trả về JSON mẫu gồm 2 KPI sản xuất." }
                        ]
                        StudioChip {
                            text: modelData.label
                            clickable: true
                            implicitHeight: 26
                            tooltipText: modelData.prompt
                            onClicked: studio.sendChatMessage(modelData.prompt)
                        }
                    }
                }
            }

            ListView {
                id: chatListView
                objectName: "chatMessagesList"
                visible: studio.chatMessages.length > 0
                anchors.fill: parent
                anchors.margins: 12
                clip: true
                spacing: 10
                model: studio.chatMessages
                ScrollBar.vertical: StudioScrollBar {}

                onCountChanged: Qt.callLater(function() { chatListView.positionViewAtEnd() })

                delegate: Item {
                    width: ListView.view.width
                    implicitHeight: bubbleRect.implicitHeight

                    property bool isUser: modelData.role === "user"
                    property bool isError: modelData.role === "error"

                    Rectangle {
                        id: bubbleRect
                        width: isUser ? Math.min(parent.width * 0.76, Math.max(160, msgCol.implicitWidth + 24)) : parent.width * 0.88
                        anchors.right: isUser ? parent.right : undefined
                        anchors.left: isUser ? undefined : parent.left
                        implicitHeight: msgCol.implicitHeight + 18
                        radius: DesignTokens.rMd
                        color: isUser
                               ? studio.palette.selectedBg
                               : (isError ? studio.palette.ragRedSoft : studio.palette.surfaceRaised)
                        border.width: 1
                        border.color: isUser
                                      ? studio.palette.selectedBorder
                                      : (isError ? studio.palette.ragRed : studio.palette.border)

                        ColumnLayout {
                            id: msgCol
                            anchors.left: parent.left; anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: 9
                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                Text {
                                    text: isUser ? "Bạn" : (isError ? (modelData.error_code || "LỖI") : (modelData.model || "AI"))
                                    color: isUser
                                           ? studio.palette.selectedAccent
                                           : (isError ? studio.palette.ragRed : studio.palette.accentFg)
                                    font.family: isUser ? studio.sansFont : studio.monoFont
                                    font.pixelSize: 10
                                    font.weight: Font.Bold
                                }
                                StudioChip {
                                    visible: Boolean(modelData.is_reasoning)
                                    text: "Suy luận"
                                    tone: "amber"
                                    implicitHeight: 18
                                }
                                StudioChip {
                                    visible: Boolean(modelData.is_streaming) && !Boolean(modelData.is_reasoning)
                                    text: "Đang trả lời"
                                    tone: "accent"
                                    implicitHeight: 18
                                }
                                StudioChip {
                                    visible: Number(modelData.retry_count || 0) > 0
                                    text: "×" + modelData.retry_count
                                    monospace: true
                                    tone: "amber"
                                    implicitHeight: 18
                                    tooltipText: "Tự thử lại " + modelData.retry_count + " lần"
                                }
                                Item { Layout.fillWidth: true }
                                Text {
                                    text: modelData.timestamp || ""
                                    color: studio.palette.textMuted
                                    font.family: studio.monoFont
                                    font.pixelSize: 9
                                }
                            }

                            TextEdit {
                                Layout.fillWidth: true
                                readOnly: true
                                selectByMouse: true
                                wrapMode: TextEdit.Wrap
                                text: {
                                    var c = String(modelData.content || "")
                                    if (c.length > 0) return c
                                    if (modelData.is_reasoning) return "Đang suy luận..."
                                    if (modelData.is_streaming) return "Đang chờ phản hồi..."
                                    return ""
                                }
                                color: isError ? studio.palette.ragRed : studio.palette.text
                                selectionColor: DesignTokens.withAlpha(studio.palette.accent, 0.3)
                                font.family: studio.sansFont
                                font.pixelSize: 12
                            }

                            RowLayout {
                                visible: !isUser && !isError && !Boolean(modelData.is_streaming) && (Number(modelData.total_tokens || 0) > 0 || Number(modelData.duration_ms || 0) > 0)
                                Layout.fillWidth: true
                                spacing: 8
                                Text {
                                    text: chatPanel.formatTok(modelData.prompt_tokens) + " → " + chatPanel.formatTok(modelData.completion_tokens) + " tok"
                                          + (Number(modelData.reasoning_tokens || 0) > 0 ? (" · R:" + chatPanel.formatTok(modelData.reasoning_tokens)) : "")
                                          + (Number(modelData.duration_ms || 0) > 0 ? (" · " + chatPanel.formatDur(modelData.duration_ms)) : "")
                                    color: studio.palette.textMuted
                                    font.family: studio.monoFont; font.pixelSize: 10
                                }
                                Item { Layout.fillWidth: true }
                            }

                            RowLayout {
                                visible: isError && String(modelData.diagnostic || "").length > 0
                                Layout.fillWidth: true
                                spacing: 6
                                Item { Layout.fillWidth: true }
                                StudioButton {
                                    text: "Chẩn đoán"
                                    iconName: "copy"
                                    variant: "secondary"
                                    implicitHeight: 24; fontSize: 10; iconSize: 11; horizontalPadding: 8
                                    tooltipText: "Sao chép chẩn đoán (đã ẩn API key, mật khẩu proxy & header phụ)"
                                    onClicked: studio.copyChatDiagnostic(String(modelData.diagnostic || ""))
                                }
                            }
                        }
                    }
                }
            }
        }

        // ==================== KHUNG NHẬP GỌN ====================
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: Math.min(130, Math.max(50, inputRow.implicitHeight + 12))
            radius: DesignTokens.rLg
            color: studio.palette.surfaceRaised
            border.width: 1
            border.color: chatInputArea.activeFocus ? studio.palette.focusRing : studio.palette.border

            RowLayout {
                id: inputRow
                anchors.fill: parent
                anchors.margins: 6
                spacing: 8

                ScrollView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    ScrollBar.vertical: StudioScrollBar {}

                    TextArea {
                        id: chatInputArea
                        objectName: "chatInputArea"
                        readOnly: studio.isChatStreaming || studio.isChatStopping
                        placeholderText: "Nhập tin nhắn..."
                        color: studio.palette.text
                        placeholderTextColor: studio.palette.textMuted
                        selectionColor: DesignTokens.withAlpha(studio.palette.accent, 0.3)
                        font.family: studio.sansFont
                        font.pixelSize: 12
                        wrapMode: TextArea.Wrap
                        padding: 6
                        background: Item {}

                        Keys.onPressed: function(event) {
                            if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                                if (event.modifiers & Qt.ShiftModifier) {
                                    return
                                }
                                event.accepted = true
                                chatPanel.submitPrompt()
                            }
                        }
                    }
                }

                StudioButton {
                    objectName: "chatSendBtn"
                    Layout.alignment: Qt.AlignBottom
                    text: "Gửi"
                    iconName: "send"
                    variant: "primary"
                    enabled: !studio.isChatStreaming && !studio.isChatStopping
                    implicitHeight: 34; fontSize: 12; iconSize: 13; horizontalPadding: 14
                    tooltipText: studio.isChatStreaming ? "Đang chờ phản hồi…" : "Gửi (Enter · Shift+Enter xuống dòng)"
                    onClicked: chatPanel.submitPrompt()
                }

                StudioButton {
                    objectName: "chatStopBtn"
                    Layout.alignment: Qt.AlignBottom
                    visible: studio.isChatStreaming || studio.isChatStopping
                    enabled: studio.isChatStreaming && !studio.isChatStopping
                    text: studio.isChatStopping ? "Đang dừng…" : "Dừng"
                    iconName: "stop"
                    variant: "danger"
                    implicitHeight: 34; fontSize: 12; iconSize: 13; horizontalPadding: 13
                    tooltipText: studio.isChatStopping ? "Đang hủy stream…" : "Dừng ngay phản hồi đang stream"
                    onClicked: studio.stopChat()
                }
            }
        }
    }
}
