import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Trình sửa trực tiếp nội dung slide gọn sạch (Form + JSON + Undo/Redo + Tách/Gộp + QC)
Rectangle {
    id: editorRoot
    color: studio.palette.surfaceRaised
    border.width: 1
    border.color: studio.palette.border
    radius: DesignTokens.rLg

    property bool showJsonTab: false

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            IconGlyph { name: "edit"; width: 14; height: 14; strokeColor: studio.palette.accent }
            Text {
                text: "Slide " + (studio.selectedSlideIndex + 1)
                color: studio.palette.text
                font.family: studio.sansFont
                font.pixelSize: 12
                font.weight: Font.DemiBold
            }

            Item { Layout.fillWidth: true }

            StudioSegmented {
                compact: true
                items: ["Form", "JSON"]
                currentIndex: editorRoot.showJsonTab ? 1 : 0
                onActivated: function(idx) { editorRoot.showJsonTab = (idx === 1) }
            }

            StudioButton {
                iconName: "undo"; variant: "secondary"; implicitHeight: 26; implicitWidth: 26; iconSize: 13
                enabled: studio.canUndo; tooltipText: "Hoàn tác (Ctrl+Z)"
                onClicked: studio.undo()
            }
            StudioButton {
                iconName: "redo"; variant: "secondary"; implicitHeight: 26; implicitWidth: 26; iconSize: 13
                enabled: studio.canRedo; tooltipText: "Làm lại (Ctrl+Y)"
                onClicked: studio.redo()
            }
            StudioButton {
                text: "Tách"; variant: "secondary"; implicitHeight: 26; fontSize: 11; horizontalPadding: 8
                tooltipText: "Tách slide thành 2"
                onClicked: studio.splitCurrentSlide(studio.selectedSlideIndex)
            }
            StudioButton {
                text: "Gộp"; variant: "secondary"; implicitHeight: 26; fontSize: 11; horizontalPadding: 8
                enabled: studio.selectedSlideIndex + 1 < studio.slidesList.length
                tooltipText: "Gộp với slide sau"
                onClicked: studio.mergeSlideWithNext(studio.selectedSlideIndex)
            }
            StudioButton {
                text: "QC"; iconName: "shield"; variant: "accentSoft"; implicitHeight: 26; fontSize: 11; iconSize: 12; horizontalPadding: 8
                tooltipText: "Chạy kiểm định cục bộ"
                onClicked: studio.runLocalCodeQc()
            }
        }

        Flickable {
            visible: !editorRoot.showJsonTab
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: width
            contentHeight: formCol.implicitHeight + 8
            clip: true
            ScrollBar.vertical: StudioScrollBar {}

            ColumnLayout {
                id: formCol
                width: parent.width - 8
                spacing: 7

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    ColumnLayout {
                        Layout.preferredWidth: 175
                        spacing: 3
                        Text { text: "Bố cục"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                        StudioDropdown {
                            Layout.fillWidth: true; compact: true
                            model: studio.layoutsList
                            textRole: "name"
                            currentIndex: {
                                var cur = String(studio.selectedSlide.layout || "agenda")
                                for (var i = 0; i < studio.layoutsList.length; i++)
                                    if (studio.layoutsList[i].id === cur) return i
                                return 0
                            }
                            onActivated: function(idx) {
                                if (idx >= 0 && idx < studio.layoutsList.length)
                                    studio.updateCurrentSlideField("layout", studio.layoutsList[idx].id)
                            }
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 3
                        Text { text: "Tiêu đề"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                        StudioTextField {
                            Layout.fillWidth: true; implicitHeight: 30; fontSize: 12
                            text: studio.selectedSlide.title || ""
                            onEditingFinished: studio.updateCurrentSlideField("title", text)
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true; spacing: 3
                    Text { text: "Kết luận"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                    StudioTextField {
                        Layout.fillWidth: true; implicitHeight: 28; fontSize: 11
                        text: studio.selectedSlide.conclusion || ""
                        onEditingFinished: studio.updateCurrentSlideField("conclusion", text)
                    }
                }

                RowLayout {
                    Layout.fillWidth: true; spacing: 10
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 3
                        Text { text: "Ý chính"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                        Rectangle {
                            Layout.fillWidth: true; Layout.preferredHeight: 64; radius: DesignTokens.rMd
                            color: studio.palette.surfaceAlt; border.width: 1; border.color: bulletsArea.activeFocus ? studio.palette.accent : studio.palette.border
                            TextArea {
                                id: bulletsArea; anchors.fill: parent; padding: 7
                                text: (studio.selectedSlide.bullets || []).join("\n")
                                color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 11; wrapMode: TextArea.Wrap; background: Item {}
                                onEditingFinished: studio.updateCurrentSlideField("bullets_text", text)
                            }
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 3
                        Text { text: "Ghi chú"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                        Rectangle {
                            Layout.fillWidth: true; Layout.preferredHeight: 64; radius: DesignTokens.rMd
                            color: studio.palette.surfaceAlt; border.width: 1; border.color: notesArea.activeFocus ? studio.palette.accent : studio.palette.border
                            TextArea {
                                id: notesArea; anchors.fill: parent; padding: 7
                                text: studio.selectedSlide.notes || ""
                                color: studio.palette.text; font.family: studio.sansFont; font.pixelSize: 11; wrapMode: TextArea.Wrap; background: Item {}
                                onEditingFinished: studio.updateCurrentSlideField("notes", text)
                            }
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true; spacing: 3
                    Text { text: "Nguồn"; color: studio.palette.textMuted; font.family: studio.sansFont; font.pixelSize: 10; font.weight: Font.Medium }
                    StudioTextField {
                        Layout.fillWidth: true; implicitHeight: 28; fontSize: 11
                        text: studio.selectedSlide.source || ""
                        onEditingFinished: studio.updateCurrentSlideField("source", text)
                    }
                }
            }
        }

        ColumnLayout {
            visible: editorRoot.showJsonTab
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 6

            Rectangle {
                Layout.fillWidth: true; Layout.fillHeight: true; radius: DesignTokens.rMd
                color: studio.palette.bg; border.width: 1; border.color: studio.palette.border; clip: true
                ScrollView {
                    anchors.fill: parent; ScrollBar.vertical: StudioScrollBar {}
                    TextArea {
                        id: jsonArea; padding: 8
                        text: studio.selectedSlideJson
                        color: studio.palette.text; font.family: studio.monoFont; font.pixelSize: 10; wrapMode: TextArea.NoWrap; background: Item {}
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                StudioButton {
                    text: "Áp dụng"; iconName: "check"; variant: "primary"
                    implicitHeight: 28; fontSize: 11
                    onClicked: studio.updateCurrentSlideJson(jsonArea.text)
                }
            }
        }
    }
}
