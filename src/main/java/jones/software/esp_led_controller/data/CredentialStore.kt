package jones.software.esp_led_controller.data

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import androidx.core.content.edit
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Local, per-device owner keys encrypted using Android Keystore AES-GCM.
 * Never place owner keys in a plain preference or Android backup.
 * Disable app-data backup for this credential store in the manifest.
 */
class CredentialStore(context: Context) {
    private val prefs =
        context.applicationContext.getSharedPreferences("esp_owner_keys", Context.MODE_PRIVATE)
    private val alias = "esp_led_controller_owner_key"
    private val keyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }

    private fun wrappingKey(): SecretKey {
        val existing = keyStore.getKey(alias, null) as? SecretKey
        if (existing != null) return existing
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").apply {
            init(
                KeyGenParameterSpec.Builder(
                    alias,
                    KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
                )
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                    .setKeySize(256).build()
            )
        }.generateKey()
    }

    fun save(deviceId: String, secret: ByteArray) {

        require(secret.size == 32)

        val cipher = Cipher.getInstance("AES/GCM/NoPadding")

        cipher.init(
            Cipher.ENCRYPT_MODE,
            wrappingKey()
        )

        cipher.updateAAD(
            deviceId.toByteArray(Charsets.UTF_8)
        )

        val encoded = cipher.iv + cipher.doFinal(secret)

        prefs.edit(commit = true) {
            putString(
                deviceId,
                Base64.encodeToString(
                    encoded,
                    Base64.NO_WRAP
                )
            )
        }
    }

    fun load(deviceId: String): ByteArray? {
        val stored = prefs.getString(deviceId, null) ?: return null
        return try {
            val data = Base64.decode(stored, Base64.NO_WRAP)
            if (data.size < 29) return null
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(
                Cipher.DECRYPT_MODE,
                wrappingKey(),
                GCMParameterSpec(128, data.copyOfRange(0, 12))
            )
            cipher.updateAAD(deviceId.toByteArray(Charsets.UTF_8))
            cipher.doFinal(data.copyOfRange(12, data.size)).takeIf { it.size == 32 }
        } catch (_: Exception) {
            null
        }
    }

    fun delete(deviceId: String) {
        prefs.edit(commit = true) { remove(deviceId) }
    }

    fun hasCredential(deviceId: String): Boolean {
        return load(deviceId) != null
    }
}
