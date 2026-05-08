import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

// Simplified virtual board: just LEDs / RGB / OLED / Buttons.
Rectangle {
    id: root

    property bool interactive: true
    signal buttonChanged(string which, bool pressed)

    // Bind directly to bridge's typed properties (each has its own notify
    // signal — a single QVariantMap doesn't propagate inner mutations).
    readonly property bool ledRedOn:    bridge.ledRedOn
    readonly property bool ledYellowOn: bridge.ledYellowOn
    readonly property bool ledGreenOn:  bridge.ledGreenOn
    readonly property bool buttonAOn:   bridge.buttonAOn
    readonly property bool buttonBOn:   bridge.buttonBOn
    readonly property string np0:       bridge.np0Color
    readonly property string np1:       bridge.np1Color
    readonly property string np2:       bridge.np2Color
    readonly property var oledLines:    bridge.oledLines

    color: Theme.boardBg
    radius: Theme.radius
    border.color: Theme.boardBorder
    border.width: 3
    implicitHeight: 340
    clip: true

    // ----- Title bar -----
    Rectangle {
        id: titleBar
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        height: 28
        color: Theme.titleBar
        topLeftRadius: Theme.radius
        topRightRadius: Theme.radius

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            spacing: 8
            Text {
                text: "🟢 EZ Start Kit+ — 虛擬開發板 / Virtual Board"
                color: Theme.titleText
                font.family: Theme.fontFamily
                font.pixelSize: 13
                font.bold: true
            }
            Item { Layout.fillWidth: true }
            Text {
                visible: root.interactive
                text: "🖱️ 可以點按鈕 / Click buttons"
                color: Theme.titleText
                font.family: Theme.fontFamily
                font.pixelSize: 12
            }
        }
    }

    // ----- Main content area -----
    ColumnLayout {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: titleBar.bottom
        anchors.bottom: parent.bottom
        anchors.margins: 18
        spacing: 28

        // ===== TOP: OLED Display (taller, 8-line capable like real 128x64) =====
        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 130

            Rectangle {
                id: oledFrame
                anchors.centerIn: parent
                width: 320; height: 130
                radius: 8
                color: "#1F2937"
                border.color: "#92400E"
                border.width: 2

                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 6
                    color: "#000000"
                    radius: 3

                    Column {
                        anchors.fill: parent
                        anchors.margins: 6
                        spacing: 1
                        Repeater {
                            model: root.oledLines
                            delegate: Text {
                                text: modelData
                                color: "#FFFFFF"
                                font.family: "Microsoft JhengHei"
                                font.pixelSize: 13
                                width: parent.width
                                elide: Text.ElideRight
                            }
                        }
                    }

                    Text {
                        anchors.centerIn: parent
                        visible: root.oledLines.length === 0
                        text: "OLED 顯示器 / Display"
                        color: "#374151"
                        font.family: Theme.fontMono
                        font.pixelSize: 14
                    }
                }
            }
            Text {
                anchors.top: oledFrame.bottom
                anchors.topMargin: 2
                anchors.horizontalCenter: oledFrame.horizontalCenter
                text: "1.3吋 OLED 128×64"
                color: "#92400E"
                font.family: Theme.fontFamily
                font.pixelSize: 10
            }
        }

        // ===== BOTTOM: three groups, evenly spaced and centered =====
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.alignment: Qt.AlignHCenter
            spacing: 56

            // ----- LED group -----
            ColumnLayout {
                spacing: 4
                Layout.alignment: Qt.AlignVCenter

                RowLayout {
                    spacing: 22
                    Layout.alignment: Qt.AlignHCenter

                    // RED
                    Item {
                        Layout.preferredWidth: 38; Layout.preferredHeight: 38
                        Rectangle {
                            anchors.centerIn: parent
                            width: 32; height: 32; radius: 16
                            color: root.ledRedOn ? "#EF4444" : "#1F2937"
                            border.color: "#EF4444"
                            border.width: 2
                            Behavior on color { ColorAnimation { duration: 100 } }
                            Rectangle {
                                anchors.centerIn: parent
                                width: parent.width + 18; height: parent.height + 18
                                radius: width / 2
                                color: "transparent"
                                border.color: "#EF4444"
                                border.width: 4
                                opacity: root.ledRedOn ? 0.55 : 0
                                Behavior on opacity { NumberAnimation { duration: 150 } }
                            }
                        }
                    }

                    // YELLOW
                    Item {
                        Layout.preferredWidth: 38; Layout.preferredHeight: 38
                        Rectangle {
                            anchors.centerIn: parent
                            width: 32; height: 32; radius: 16
                            color: root.ledYellowOn ? "#FBBF24" : "#1F2937"
                            border.color: "#FBBF24"
                            border.width: 2
                            Behavior on color { ColorAnimation { duration: 100 } }
                            Rectangle {
                                anchors.centerIn: parent
                                width: parent.width + 18; height: parent.height + 18
                                radius: width / 2
                                color: "transparent"
                                border.color: "#FBBF24"
                                border.width: 4
                                opacity: root.ledYellowOn ? 0.55 : 0
                                Behavior on opacity { NumberAnimation { duration: 150 } }
                            }
                        }
                    }

                    // GREEN
                    Item {
                        Layout.preferredWidth: 38; Layout.preferredHeight: 38
                        Rectangle {
                            anchors.centerIn: parent
                            width: 32; height: 32; radius: 16
                            color: root.ledGreenOn ? "#22C55E" : "#1F2937"
                            border.color: "#22C55E"
                            border.width: 2
                            Behavior on color { ColorAnimation { duration: 100 } }
                            Rectangle {
                                anchors.centerIn: parent
                                width: parent.width + 18; height: parent.height + 18
                                radius: width / 2
                                color: "transparent"
                                border.color: "#22C55E"
                                border.width: 4
                                opacity: root.ledGreenOn ? 0.55 : 0
                                Behavior on opacity { NumberAnimation { duration: 150 } }
                            }
                        }
                    }
                }

                RowLayout {
                    spacing: 22
                    Layout.alignment: Qt.AlignHCenter
                    Text { text: "16 R"; color: "#EF4444"; font.family: Theme.fontMono; font.pixelSize: 11; font.bold: true; Layout.preferredWidth: 38; horizontalAlignment: Text.AlignHCenter }
                    Text { text: "12 Y"; color: "#B45309"; font.family: Theme.fontMono; font.pixelSize: 11; font.bold: true; Layout.preferredWidth: 38; horizontalAlignment: Text.AlignHCenter }
                    Text { text: "13 G"; color: "#15803D"; font.family: Theme.fontMono; font.pixelSize: 11; font.bold: true; Layout.preferredWidth: 38; horizontalAlignment: Text.AlignHCenter }
                }

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "5mm LED"
                    color: Theme.boardLabel
                    font.family: Theme.fontFamily
                    font.pixelSize: 10
                }
            }

            // ----- Button group -----
            ColumnLayout {
                spacing: 4
                Layout.alignment: Qt.AlignVCenter

                RowLayout {
                    spacing: 18
                    Layout.alignment: Qt.AlignHCenter

                    // Button A — simplified, no Layout entanglement
                    Item {
                        Layout.preferredWidth: 50
                        Layout.preferredHeight: 50

                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            color: root.buttonAOn ? "#1E3A8A" : "#0F172A"
                            border.color: "#60A5FA"
                            border.width: 2

                            Rectangle {
                                anchors.centerIn: parent
                                width: 28; height: 28
                                radius: 14
                                color: root.buttonAOn ? "#3B82F6" : "#60A5FA"
                                border.color: "#FFFFFF55"
                                border.width: 1
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            enabled: root.interactive
                            onPressed: root.buttonChanged("a", true)
                            onReleased: root.buttonChanged("a", false)
                            onCanceled: root.buttonChanged("a", false)
                        }
                    }

                    // Button B
                    Item {
                        Layout.preferredWidth: 50
                        Layout.preferredHeight: 50

                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            color: root.buttonBOn ? "#7C2D12" : "#0F172A"
                            border.color: "#F472B6"
                            border.width: 2

                            Rectangle {
                                anchors.centerIn: parent
                                width: 28; height: 28
                                radius: 14
                                color: root.buttonBOn ? "#EC4899" : "#F472B6"
                                border.color: "#FFFFFF55"
                                border.width: 1
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            enabled: root.interactive
                            onPressed: root.buttonChanged("b", true)
                            onReleased: root.buttonChanged("b", false)
                            onCanceled: root.buttonChanged("b", false)
                        }
                    }
                }

                RowLayout {
                    spacing: 18
                    Layout.alignment: Qt.AlignHCenter
                    Text { text: "A (5)";  color: "#1E40AF"; font.family: Theme.fontMono; font.pixelSize: 11; font.bold: true; Layout.preferredWidth: 50; horizontalAlignment: Text.AlignHCenter }
                    Text { text: "B (36)"; color: "#9D174D"; font.family: Theme.fontMono; font.pixelSize: 11; font.bold: true; Layout.preferredWidth: 50; horizontalAlignment: Text.AlignHCenter }
                }

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "按鈕 / Buttons"
                    color: Theme.boardLabel
                    font.family: Theme.fontFamily
                    font.pixelSize: 10
                }
            }

            // ----- RGB LED group -----
            ColumnLayout {
                spacing: 4
                Layout.alignment: Qt.AlignVCenter

                RowLayout {
                    spacing: 6
                    Layout.alignment: Qt.AlignHCenter

                    Repeater {
                        model: [root.np0, root.np1, root.np2]
                        delegate: Rectangle {
                            Layout.preferredWidth: 36; Layout.preferredHeight: 36
                            radius: 6
                            color: modelData
                            border.color: "#FFFFFF55"
                            border.width: 2
                            Behavior on color { ColorAnimation { duration: 120 } }
                            Rectangle {
                                anchors.centerIn: parent
                                width: parent.width + 16; height: parent.height + 16
                                radius: 8
                                color: "transparent"
                                border.color: parent.color
                                border.width: 3
                                opacity: parent.color === Theme.ledOff ? 0 : 0.45
                                Behavior on opacity { NumberAnimation { duration: 150 } }
                            }
                        }
                    }
                }

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: "RGB LED ×3 (WS2812)  pin 26"
                    color: Theme.boardLabel
                    font.family: Theme.fontFamily
                    font.pixelSize: 10
                }
            }
        }
    }
}
