package jones.software.esp_led_controller.ble.bleprotocol

import jones.software.esp_led_controller.ble.BleManager
import jones.software.esp_led_controller.data.CredentialStore
import org.json.JSONObject
import java.security.SecureRandom
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/** Owner lifecycle. Uses the ESP firmware's HMAC-SHA256 challenge protocol.
 * Provisioning is explicit, never triggered merely by connecting.
 * First-time key transfer is unencrypted on the current ESP firmware.
 */
class BleAuthentication(private val ble: BleManager, private val credentials: CredentialStore) {
    private fun hex(bytes: ByteArray) = bytes.joinToString("") { "%02x".format(it.toInt() and 255) }
    private fun decodeHex(text: String): ByteArray {
        require(text.length % 2 == 0)
        return ByteArray(text.length / 2) { i -> text.substring(i * 2, i * 2 + 2).toInt(16).toByte() }
    }
    private suspend fun command(json: JSONObject): JSONObject = JSONObject(ble.request(json.toString()))
    private fun success(result: JSONObject): Boolean = result.optBoolean("ok", false)

    suspend fun provision(deviceId: String): JSONObject {
        // Persist the new key before sending it so a lost response doesn't strand ownership.
        val key = ByteArray(32).also { SecureRandom().nextBytes(it) }
        credentials.save(deviceId, key)
        val result = command(JSONObject().put("cmd", "provision").put("key", hex(key)))
        // If response is ambiguous, retain the key for a future auth attempt.
        if (!success(result) && result.optString("error") == "already_provisioned_or_locked") {
            credentials.delete(deviceId)
        }
        return result
    }

    suspend fun authenticate(deviceId: String): JSONObject {
        val key = credentials.load(deviceId)
            ?: return JSONObject().put("ok", false).put("error", "owner_key_not_on_this_phone")
        val challenge = command(JSONObject().put("cmd", "challenge"))
        if (!success(challenge)) return challenge
        val nonce = decodeHex(challenge.getJSONObject("data").getString("nonce"))
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(key, "HmacSHA256"))
        return command(JSONObject().put("cmd", "authenticate").put("proof", hex(mac.doFinal(nonce))))
    }

    suspend fun release(deviceId: String): JSONObject {
        val result = command(JSONObject().put("cmd", "release_owner"))
        if (success(result)) credentials.delete(deviceId)
        return result
    }

    fun hasCredential(deviceId: String) = credentials.load(deviceId) != null
}
