package jones.software.esp_led_controller

import jones.software.esp_led_controller.ble.bleprotocol.BleProtocol
import org.junit.Assert.*
import org.junit.Test

class BleProtocolTest {

    @Test
    fun commandEncoding() {

        val json = """{"cmd":"get_device_info"}"""

        val packets = BleProtocol.encodeCommand(json)

        assertTrue(packets.isNotEmpty())

        assertTrue(
            packets.all { it.size <= 20 }
        )

        assertEquals(
            1,
            packets.last()[0].toInt()
        )

        val reconstructed = packets
            .flatMap { it.drop(1) }
            .toByteArray()
            .toString(Charsets.UTF_8)

        assertEquals(json, reconstructed)
    }

    @Test
    fun responseReassembly() {

        val assembler = BleProtocol.ResponseAssembler()

        val first = byteArrayOf(
            0, 0
        ) + """{"ok":""".toByteArray()

        val second = byteArrayOf(
            1, 1
        ) + """true}""".toByteArray()

        assertNull(assembler.accept(first))

        assertEquals(
            """{"ok":true}""",
            assembler.accept(second)
        )
    }
}