package jones.software.esp_led_controller.ble.bleprotocol

import java.io.ByteArrayOutputStream
import java.util.UUID

object BleProtocol {

    // ------------------
    // ESP32 BLE Service
    // ------------------

    val SERVICE_UUID: UUID = UUID.fromString(
        "c70f1000-1a5b-4e77-9f3d-7b6e21c84001"
    )

    val RX_UUID: UUID = UUID.fromString(
        "c70f1001-1a5b-4e77-9f3d-7b6e21c84001"
    )

    val TX_UUID: UUID = UUID.fromString(
        "c70f1002-1a5b-4e77-9f3d-7b6e21c84001"
    )

    const val DEVICE_NAME = "TruckLED"

    const val RX_CHUNK_SIZE = 19
    const val TX_CHUNK_SIZE = 18

    // ------------------
    // Outgoing Commands
    // ------------------

    fun encodeCommand(json: String): List<ByteArray> {

        val bytes = json.toByteArray(Charsets.UTF_8)

        require(bytes.size <= 512) {
            "Command exceeds ESP32 request limit"
        }

        val packets = mutableListOf<ByteArray>()

        for (offset in bytes.indices step RX_CHUNK_SIZE) {

            val end = minOf(
                offset + RX_CHUNK_SIZE,
                bytes.size
            )

            val finalPacket = end == bytes.size

            val chunk = bytes.copyOfRange(offset, end)

            val packet = byteArrayOf(
                if (finalPacket) 1 else 0
            ) + chunk

            packets.add(packet)
        }

        return packets
    }

    // ------------------
    // Incoming Responses
    // ------------------

    class ResponseAssembler {

        private val buffer = ByteArrayOutputStream()

        private var expectedSequence = 0

        fun accept(packet: ByteArray): String? {

            require(packet.size >= 2) {
                "Invalid BLE response packet"
            }

            val sequence = packet[0].toInt() and 0xFF
            val finalPacket = packet[1].toInt() == 1

            require(sequence == expectedSequence % 256) {
                "Unexpected BLE packet sequence"
            }

            expectedSequence++

            buffer.write(
                packet,
                2,
                packet.size - 2
            )

            if (!finalPacket) {
                return null
            }

            val response = buffer.toByteArray()
                .toString(Charsets.UTF_8)

            reset()

            return response
        }

        fun reset() {
            buffer.reset()
            expectedSequence = 0
        }
    }
}