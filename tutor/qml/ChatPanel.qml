import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

Item {
    id: root

    property var chatModel
    property bool showCode: false
    property bool busy: false
    property bool listening: false
    signal submitted(string text)
    signal voicePressed()

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.spacing

        // ---- Message list ----
        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14
            clip: true
            model: root.chatModel

            // Smooth scroll to newest
            onCountChanged: positionViewAtEnd()

            add: Transition {
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 220 }
                NumberAnimation { property: "y"; from: -10; to: 0; duration: 220; easing.type: Easing.OutBack }
            }

            delegate: Item {
                id: row
                width: list.width
                height: bubbleRow.implicitHeight + 8

                RowLayout {
                    id: bubbleRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    spacing: 10
                    layoutDirection: model.role === "kid" ? Qt.RightToLeft : Qt.LeftToRight

                    // Avatar
                    Rectangle {
                        Layout.preferredWidth: 44
                        Layout.preferredHeight: 44
                        Layout.alignment: Qt.AlignTop
                        radius: 22
                        color: {
                            if (model.role === "kid")    return Theme.bubbleKid;
                            if (model.role === "system") return Theme.bubbleSystem;
                            return Theme.bubbleAi;
                        }
                        border.width: 2
                        border.color: {
                            if (model.role === "kid")    return Theme.bubbleKidBorder;
                            if (model.role === "system") return Theme.bubbleSystemBorder;
                            return Theme.bubbleAiBorder;
                        }
                        Text {
                            anchors.centerIn: parent
                            text: {
                                if (model.role === "kid")    return "🧒";
                                if (model.role === "system") return "📋";
                                return "🤖";
                            }
                            font.pixelSize: 22
                        }
                    }

                    // Bubble
                    Rectangle {
                        id: bubble
                        Layout.maximumWidth: list.width * 0.78
                        Layout.preferredWidth: contentCol.implicitWidth + 32
                        Layout.minimumHeight: 44
                        implicitHeight: contentCol.implicitHeight + 22
                        radius: Theme.radius
                        color: {
                            if (model.role === "kid")    return Theme.bubbleKid;
                            if (model.role === "system") return Theme.bubbleSystem;
                            return Theme.bubbleAi;
                        }
                        border.width: 2
                        border.color: {
                            if (model.role === "kid")    return Theme.bubbleKidBorder;
                            if (model.role === "system") return Theme.bubbleSystemBorder;
                            return Theme.bubbleAiBorder;
                        }

                        ColumnLayout {
                            id: contentCol
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.leftMargin: 16
                            anchors.rightMargin: 16
                            anchors.topMargin: 11
                            spacing: 8

                            Text {
                                text: model.text || ""
                                color: Theme.text
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.fontMd
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                                Layout.maximumWidth: list.width * 0.74
                            }

                            // Auto-fitting code panel
                            Rectangle {
                                visible: root.showCode && (model.code || "").length > 0
                                Layout.fillWidth: true
                                Layout.maximumWidth: list.width * 0.74
                                Layout.bottomMargin: 8
                                color: Theme.codeBg
                                border.color: Theme.codeBorder
                                border.width: 1
                                radius: Theme.radiusSm
                                implicitHeight: codeText.implicitHeight + 20

                                Text {
                                    id: codeText
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.top: parent.top
                                    anchors.leftMargin: 12
                                    anchors.rightMargin: 12
                                    anchors.topMargin: 10
                                    text: model.code || ""
                                    font.family: Theme.fontMono
                                    font.pixelSize: Theme.fontSm
                                    color: Theme.codeText
                                    wrapMode: Text.Wrap
                                    textFormat: Text.PlainText
                                }
                            }
                        }
                    }

                    // Spacer to push bubble to one side
                    Item { Layout.fillWidth: true }
                }
            }
        }

        // ---- Input row ----
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 64
            radius: Theme.radius
            color: Theme.surface
            border.width: 2
            border.color: input.focus ? Theme.accent : Theme.border

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 12
                anchors.rightMargin: 8
                spacing: 8

                // Mic button
                Button {
                    id: micBtn
                    Layout.preferredWidth: 48
                    Layout.preferredHeight: 48
                    enabled: !root.busy

                    background: Rectangle {
                        radius: 24
                        color: root.listening
                            ? Theme.danger
                            : (micBtn.hovered ? Theme.accent : Theme.bubbleKid)
                        border.width: 2
                        border.color: root.listening ? "#B82A4F" : Theme.bubbleKidBorder

                        SequentialAnimation on scale {
                            running: root.listening
                            loops: Animation.Infinite
                            NumberAnimation { to: 1.10; duration: 400 }
                            NumberAnimation { to: 1.00; duration: 400 }
                        }
                    }
                    contentItem: Text {
                        text: root.listening ? "🔴" : "🎤"
                        font.pixelSize: 22
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }

                    ToolTip.text: root.listening ? "聽你說 / Listening…" : "點一下開始說話 / Tap to talk"
                    ToolTip.visible: hovered
                    onClicked: root.voicePressed()
                }

                TextField {
                    id: input
                    Layout.fillWidth: true
                    Layout.preferredHeight: 48
                    placeholderText: "你想做什麼？例：讓紅燈閃 5 次 ✨"
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontLg
                    color: Theme.text
                    placeholderTextColor: Theme.textDim
                    background: Rectangle { color: "transparent" }
                    enabled: !root.busy
                    Keys.onReturnPressed: sendBtn.clicked()
                    Keys.onEnterPressed: sendBtn.clicked()
                }

                Button {
                    id: sendBtn
                    Layout.preferredWidth: 96
                    Layout.preferredHeight: 48
                    enabled: !root.busy && input.text.trim().length > 0

                    background: Rectangle {
                        radius: 24
                        color: sendBtn.enabled
                            ? (sendBtn.pressed ? "#0F7494" : (sendBtn.hovered ? "#1AA0CC" : Theme.info))
                            : Theme.surface2
                        border.width: 0

                        Behavior on color { ColorAnimation { duration: 120 } }
                    }
                    contentItem: Text {
                        text: root.busy ? "⏳" : "送出 ✨"
                        color: sendBtn.enabled ? "#FFFFFF" : Theme.textDim
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontLg
                        font.bold: true
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    onClicked: {
                        if (input.text.trim().length === 0) return
                        root.submitted(input.text.trim())
                        input.text = ""
                    }
                }
            }
        }
    }

    // Public method for voice backend to push transcribed text into the input
    function setInputText(t) { input.text = t }
}
