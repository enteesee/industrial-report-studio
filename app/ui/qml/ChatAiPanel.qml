import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Mục Chat AI riêng (test API trực tiếp): streaming từng phần, token vào/ra, thời lượng, chẩn đoán scrub, Enter gửi / Shift+Enter xuống dòng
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
        if (txt.length === 0 || studio.isChatStreaming) return
        chatInputArea.text = ""
        studio.sendChatMessage(txt)
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        // ==================== HEADER CHAT AI ====================
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: hdrRow.implicitHeight + 16
            radius: DesignTokens.rMd
            color: studio.palette.surfaceRaised
            border.width: 1
            border.color: studio.palette.border

            RowLayout {
                id: hdrRow
                anchors.fill: parent
                anchors.margins: 8
                spacing: 10

                Rectangle {
                    width: 28; height: 28; radius: 7
                    color: studio.palette.accentSoft
                    border.width: 1; border.color: studio.palette.accentBorder
                    IconGlyph {
                        anchors.centerIn: parent
                        name: "chat"; width: 15; height: 15
                        strokeColor: studio.palette.accentFg
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    RowLayout {
                        spacing: 6
                        Text {
                            text: "Chat AI (Kiểm thử API)"
                            color: studio.palette.text
                            font.family: studio.sansFont
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }
                        StudioChip {
                            text: studio.appConfig.model || "qwen3.8-flash"
                            monospace: true
                            tone: "accent"
                            implicitHeight: 19
                        }
                        StudioChip {
                            text: "reasoning: " + (studio.appConfig.reasoning_effort || "medium")
                            monospace: true
                            tone: "neutral"
                            implicitHeight: 19
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: "Endpoint: " + (studio.chatEndpointSummary || studio.appConfig.base_url || "") + " · Chỉ gửi tới Base URL đã cấu hình, không telemetry"
                        color: studio.palette.textMuted
                        font.family: studio.monoFont
                        font.pixelSize: 10
                        elide: Text.ElideMiddle
                    }
                }

                StudioButton {
                    text: "Cài đặt API"
                    iconName: "settings"
                    variant: "secondary"
                    implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                    onClicked: chatPanel.requestOpenApiSettings()
                }

                StudioButton {
                    objectName: "clearChatBtn"
                    text: "Xóa lịch sử"
                    iconName: "trash"
                    variant: "secondary"
                    implicitHeight: 28; fontSize: 11; iconSize: 12; horizontalPadding: 9
                    enabled: studio.chatMessages.length > 0
                    onClicked: studio.clearChatHistory()
                }
            }
        }

        // ==================== KHUNG LỊCH SỬ HỘI THOẠI STREAMING ====================
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: DesignTokens.rMd
            color: studio.palette.surface
            border.width: 1
            border.color: studio.palette.border
            clip: true

            // Trạng thái trống với gợi ý test nhanh
            ColumnLayout {
                visible: studio.chatMessages.length === 0
                anchors.centerIn: parent
                width: Math.min(480, parent.width - 48)
                spacing: 10

                IconGlyph {
                    Layout.alignment: Qt.AlignHCenter
                    name: "chat"; width: 28; height: 28
                    strokeColor: studio.palette.accentFg
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "Kiểm thử trực tiếp Gateway & Model AI đã cấu hình"
                    color: studio.palette.text
                    font.family: studio.sansFont; font.pixelSize: 14; font.weight: Font.DemiBold
                }
                Text {
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    text: "Phản hồi hiển thị streaming từng phần, kèm số token vào/ra, token suy luận, thời lượng và tự động ghi vào Nhật ký AI."
                    color: studio.palette.textMuted
                    font.family: studio.sansFont; font.pixelSize: 11
                    wrapMode: Text.Wrap
                    lineHeight: 1.3
                }
                Flow {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.fillWidth: true
                    spacing: 6
                    Repeater {
                        model: [
                            "Xin chào, xác nhận model và trả lời ngắn 1 câu.",
                            "Tóm tắt 3 chỉ số OEE (A, P, Q) cho báo cáo xưởng.",
                            "Trả về JSON mẫu gồm 2 KPI sản xuất."
                        ]
                        StudioChip {
                            text: modelData
                            clickable: true
                            implicitHeight: 24
                            onClicked: studio.sendChatMessage(modelData)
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

                            // Nhãn người gửi + thời gian + trạng thái streaming/reasoning
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6
                                Text {
                                    text: isUser ? "Bạn" : (isError ? ("Lỗi API · " + (modelData.error_code || "ERROR")) : (modelData.model || "AI"))
                                    color: isUser
                                           ? studio.palette.selectedAccent
                                           : (isError ? studio.palette.ragRed : studio.palette.accentFg)
                                    font.family: isUser ? studio.sansFont : studio.monoFont
                                    font.pixelSize: 10
                                    font.weight: Font.Bold
                                }
                                StudioChip {
                                    visible: Boolean(modelData.is_reasoning)
                                    text: "Đang suy luận..."
                                    tone: "amber"
                                    implicitHeight: 18
                                }
                                StudioChip {
                                    visible: Boolean(modelData.is_streaming) && !Boolean(modelData.is_reasoning)
                                    text: "Đang truyền..."
                                    tone: "accent"
                                    implicitHeight: 18
                                }
                                StudioChip {
                                    visible: Number(modelData.retry_count || 0) > 0
                                    text: "Thử lại ×" + modelData.retry_count
                                    monospace: true
                                    tone: "amber"
                                    implicitHeight: 18
                                }
                                Item { Layout.fillWidth: true }
                                Text {
                                    text: modelData.timestamp || ""
                                    color: studio.palette.textMuted
                                    font.family: studio.monoFont
                                    font.pixelSize: 9
                                }
                            }

                            // Nội dung tin nhắn (hỗ trợ chọn/sao chép văn bản)
                            TextEdit {
                                Layout.fillWidth: true
                                readOnly: true
                                selectByMouse: true
                                wrapMode: TextEdit.Wrap
                                text: {
                                    var c = String(modelData.content || "")
                                    if (c.length > 0) return c
                                    if (modelData.is_reasoning) return "Mô hình đang suy luận trước khi xuất câu trả lời..."
                                    if (modelData.is_streaming) return "Đang chờ phản hồi đầu tiên từ mô hình..."
                                    return ""
                                }
                                color: isError ? studio.palette.ragRed : studio.palette.text
                                selectionColor: DesignTokens.withAlpha(studio.palette.accent, 0.3)
                                font.family: studio.sansFont
                                font.pixelSize: 12
                            }

                            // Metadata token + thời lượng cho tin nhắn AI hoàn tất
                            RowLayout {
                                visible: !isUser && !isError && !Boolean(modelData.is_streaming) && (Number(modelData.total_tokens || 0) > 0 || Number(modelData.duration_ms || 0) > 0)
                                Layout.fillWidth: true
                                spacing: 8
                                Text {
                                    text: "Token: " + chatPanel.formatTok(modelData.prompt_tokens) + " vào / " + chatPanel.formatTok(modelData.completion_tokens) + " ra"
                                          + (Number(modelData.reasoning_tokens || 0) > 0 ? (" (suy luận: " + chatPanel.formatTok(modelData.reasoning_tokens) + ")") : "")
                                    color: studio.palette.textMuted
                                    font.family: studio.monoFont; font.pixelSize: 10
                                }
                                Text {
                                    visible: Number(modelData.duration_ms || 0) > 0
                                    text: "· " + chatPanel.formatDur(modelData.duration_ms)
                                    color: studio.palette.textMuted
                                    font.family: studio.monoFont; font.pixelSize: 10
                                }
                                Item { Layout.fillWidth: true }
                            }

                            // Chẩn đoán lỗi đã scrub + nút sao chép
                            RowLayout {
                                visible: isError && String(modelData.diagnostic || "").length > 0
                                Layout.fillWidth: true
                                spacing: 6
                                Text {
                                    Layout.fillWidth: true
                                    text: "Đã ẩn toàn bộ API key, mật khẩu proxy và giá trị header phụ."
                                    color: studio.palette.textMuted
                                    font.family: studio.sansFont; font.pixelSize: 10
                                    elide: Text.ElideRight
                                }
                                StudioButton {
                                    text: "Sao chép chẩn đoán"
                                    iconName: "copy"
                                    variant: "secondary"
                                    implicitHeight: 24; fontSize: 10; iconSize: 11; horizontalPadding: 8
                                    onClicked: studio.copyChatDiagnostic(String(modelData.diagnostic || ""))
                                }
                            }
                        }
                    }
                }
            }
        }

        // ==================== KHUNG NHẬP CÂU HỎI (ENTER GỬI / SHIFT+ENTER XUỐNG DÒNG) ====================
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: Math.min(140, Math.max(54, inputRow.implicitHeight + 14))
            radius: DesignTokens.rLg
            color: studio.palette.surfaceRaised
            border.width: 1
            border.color: chatInputArea.activeFocus ? studio.palette.focusRing : studio.palette.border

            RowLayout {
                id: inputRow
                anchors.fill: parent
                anchors.margins: 7
                spacing: 8

                ScrollView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    ScrollBar.vertical: StudioScrollBar {}

                    TextArea {
                        id: chatInputArea
                        objectName: "chatInputArea"
                        placeholderText: "Nhập câu hỏi kiểm thử API... (Enter để gửi, Shift+Enter xuống dòng)"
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
                                    // Shift+Enter -> chèn xuống dòng bình thường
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
                    text: studio.isChatStreaming ? "Dừng" : "Gửi"
                    iconName: studio.isChatStreaming ? "stop" : "send"
                    variant: studio.isChatStreaming ? "danger" : "primary"
                    implicitHeight: 34; fontSize: 12; iconSize: 13; horizontalPadding: 14
                    onClicked: {
                        if (studio.isChatStreaming) studio.stopChat()
                        else chatPanel.submitPrompt()
                    }
                }
            }
        }
    }
}
