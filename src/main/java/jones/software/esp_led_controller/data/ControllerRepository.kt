package jones.software.esp_led_controller.data

import jones.software.esp_led_controller.ble.BleManager
import org.json.JSONObject

/** Typed controller command gateway. Add future firmware operations here,
 * not to Bluetooth transport or Compose screens.
 */
class ControllerRepository(private val ble: BleManager) {
    suspend fun send(cmd: String, fields: JSONObject = JSONObject()): JSONObject {
        fields.put("cmd", cmd)
        return JSONObject(ble.request(fields.toString()))
    }
    suspend fun capabilities() = send("capabilities")
    suspend fun settings() = send("get_settings")
    suspend fun effects() = send("get_effects")
    suspend fun status() = send("get_status")
    suspend fun setSetting(key: String, value: Any) =
        send("set_setting", JSONObject().put("key", key).put("value", value))
    suspend fun saveSettings() = send("save_settings")
    suspend fun reloadSettings() = send("reload_settings")
    suspend fun playIdle(name: String) =
        send("play_effect", JSONObject().put("type", "idle").put("name", name))
    suspend fun playEffect(
        type: String,
        name: String
    ): JSONObject {
        return send(
            "play_effect",
            JSONObject()
                .put("type", type)
                .put("name", name)
        )
    }
    suspend fun startDemo() = send("start_demo")
    suspend fun stopDemo() = send("stop_demo")
    suspend fun nextDemo() = send("next_demo")

    suspend fun reboot() = send("reboot")
}
