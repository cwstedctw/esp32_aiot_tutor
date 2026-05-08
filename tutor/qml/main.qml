import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "."

ApplicationWindow {
    id: window
    visible: true
    width: 980
    height: 820
    minimumWidth: 720
    minimumHeight: 600
    title: "ESP32 AIOT 小老師 / Tutor"
    color: Theme.bg
    flags: Qt.Window
        | Qt.WindowTitleHint
        | Qt.WindowSystemMenuHint
        | Qt.WindowMinMaxButtonsHint
        | Qt.WindowCloseButtonHint

    // Center on the primary screen at startup so the window never opens
    // off-screen (e.g. after a multi-monitor change).
    Component.onCompleted: {
        var screen = Qt.application.screens[0]
        if (screen) {
            var sw = screen.width
            var sh = screen.height
            var w = Math.min(width, sw - 40)
            var h = Math.min(height, sh - 80)
            width = w
            height = h
            x = Math.max(20, (sw - w) / 2)
            y = Math.max(20, (sh - h) / 2)
        }
    }

    // ---- Top bar ----
    header: Rectangle {
        height: 60
        color: Theme.surface
        border.color: Theme.border
        border.width: 1

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            spacing: 12

            // Cute mascot
            Rectangle {
                Layout.preferredWidth: 44
                Layout.preferredHeight: 44
                radius: 22
                color: Theme.bubbleAi
                border.color: Theme.bubbleAiBorder
                border.width: 2
                Text {
                    anchors.centerIn: parent
                    text: "🤖"
                    font.pixelSize: 22
                }
            }

            Text {
                text: "小老師"
                color: Theme.text
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontXl
                font.bold: true
            }

            StatusPill {
                state_: bridge.deviceConnected
                    ? (bridge.deviceRunning ? "running" : "connected")
                    : (bridge.mockMode ? "mock" : "disconnected")
                label: bridge.statusLabel
            }

            ComboBox {
                id: portCombo
                Layout.preferredWidth: 160
                model: bridge.availablePorts
                enabled: !bridge.deviceRunning && !bridge.mockMode
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSm
                onActivated: bridge.selectPort(currentText)
                Component.onCompleted: {
                    if (model && model.length > 0) currentIndex = 0
                }
            }

            Button {
                Layout.preferredHeight: 36
                text: "🔄"
                onClicked: bridge.refreshPorts()
                ToolTip.text: "重新偵測 / Rescan"
                ToolTip.visible: hovered
                font.pixelSize: Theme.fontMd
                background: Rectangle { color: Theme.bubbleAi; radius: 18; border.color: Theme.bubbleAiBorder; border.width: 1 }
                padding: 6
            }

            Item { Layout.fillWidth: true }

            Switch {
                id: codeToggle
                text: "顯示程式 ⚙️"
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSm
                contentItem: Text {
                    text: codeToggle.text
                    color: Theme.text
                    font: codeToggle.font
                    leftPadding: codeToggle.indicator.width + 8
                    verticalAlignment: Text.AlignVCenter
                }
            }

            Button {
                Layout.preferredHeight: 36
                text: "🔧"
                onClicked: bridge.runEnvCheck()
                ToolTip.text: "重新檢查環境 / Recheck env"
                ToolTip.visible: hovered
                font.pixelSize: Theme.fontMd
                background: Rectangle { color: Theme.bubbleSystem; radius: 18; border.color: Theme.bubbleSystemBorder; border.width: 1 }
                padding: 6
            }
        }
    }

    // ---- Main content ----
    SplitView {
        anchors.fill: parent
        anchors.margins: 14
        orientation: Qt.Vertical

        ColumnLayout {
            SplitView.fillHeight: true
            SplitView.minimumHeight: 320
            spacing: Theme.spacing

            // Mock-mode banner
            Rectangle {
                visible: bridge.mockMode
                Layout.fillWidth: true
                implicitHeight: 36
                color: Theme.bubbleAi
                border.color: Theme.bubbleAiBorder
                border.width: 2
                radius: Theme.radius

                Text {
                    anchors.centerIn: parent
                    text: "🔧 模擬模式 — 看下方虛擬開發板的反應吧！"
                    color: Theme.info
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontMd
                    font.bold: true
                }
            }

            ChatPanel {
                id: chat
                Layout.fillWidth: true
                Layout.fillHeight: true
                chatModel: bridge.chatModel
                showCode: codeToggle.checked
                busy: bridge.busy
                listening: bridge.listening
                onSubmitted: function(text) { bridge.submit(text) }
                onVoicePressed: bridge.startVoice()
            }
        }

        // ---- Bottom: virtual board + STOP ----
        ColumnLayout {
            SplitView.preferredHeight: 360
            SplitView.minimumHeight: 280
            spacing: Theme.spacing

            BoardCanvas {
                Layout.fillWidth: true
                Layout.fillHeight: true
                interactive: bridge.mockMode
                onButtonChanged: function(which, pressed) { bridge.setButton(which, pressed) }
            }

            StopButton {
                Layout.fillWidth: true
                enabled: bridge.deviceRunning
                onClicked: bridge.stop()
            }
        }
    }

    // ---- Status bar ----
    footer: Rectangle {
        height: 28
        color: Theme.surface
        border.color: Theme.border
        border.width: 1

        Text {
            anchors.left: parent.left
            anchors.leftMargin: 14
            anchors.verticalCenter: parent.verticalCenter
            text: "✨ " + bridge.providerLabel
            color: Theme.textDim
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSm
        }
    }

    // Bridge → ChatPanel input field for voice transcription
    Connections {
        target: bridge
        function onVoiceTextReady(text) {
            chat.setInputText(text)
        }
    }
}
