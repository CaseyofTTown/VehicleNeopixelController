package jones.software.esp_led_controller.viewmodel

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import jones.software.esp_led_controller.ble.BleManager
import jones.software.esp_led_controller.ble.bleprotocol.BleAuthentication
import jones.software.esp_led_controller.data.ControllerRepository
import jones.software.esp_led_controller.data.CredentialStore
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import org.json.JSONObject

/**
 * UI-facing state coordinator. No Bluetooth callbacks, crypto, or JSON packet
 * framing in Compose. The UI observes StateFlows and invokes these methods.
 *
 * READY = BLE service available; AUTHENTICATED = owner commands allowed.
 * No automatic provisioning. Release requires explicit UI confirmation.
 * Poll status every 5 seconds only when authorized and dashboard is visible.
 */
class ControllerViewModel(application: Application) : AndroidViewModel(application) {
    private val ble = BleManager(application)
    private val credentials = CredentialStore(application)
    private val auth = BleAuthentication(ble, credentials)
    private val repository = ControllerRepository(ble)

    val discoveredDevices = ble.discoveredDevices
    val connectionState = ble.connectionState
    val isScanning = ble.isScanning
    val connectedAddress = ble.connectedAddress
    val transportError = ble.error

    private val _deviceInfo = MutableStateFlow<JSONObject?>(null)
    val deviceInfo: StateFlow<JSONObject?> = _deviceInfo.asStateFlow()
    private val _capabilities = MutableStateFlow<JSONObject?>(null)
    val capabilities: StateFlow<JSONObject?> = _capabilities.asStateFlow()
    private val _settings = MutableStateFlow<JSONObject?>(null)
    val settings: StateFlow<JSONObject?> = _settings.asStateFlow()
    private val _effects = MutableStateFlow<JSONObject?>(null)
    val effects: StateFlow<JSONObject?> = _effects.asStateFlow()
    private val _status = MutableStateFlow<JSONObject?>(null)
    val status: StateFlow<JSONObject?> = _status.asStateFlow()
    private val _authenticated = MutableStateFlow(false)
    val authenticated: StateFlow<Boolean> = _authenticated.asStateFlow()
    private val _busy = MutableStateFlow(false)
    val busy: StateFlow<Boolean> = _busy.asStateFlow()
    private val _message = MutableStateFlow<String?>(null)
    val message: StateFlow<String?> = _message.asStateFlow()
    private val _showReleaseWarning = MutableStateFlow(false)
    val showReleaseWarning: StateFlow<Boolean> = _showReleaseWarning.asStateFlow()
    private val _dashboardVisible = MutableStateFlow(false)
    val dashboardVisible: StateFlow<Boolean> = _dashboardVisible.asStateFlow()

    private var pollJob: Job? = null
    private var activeJob: Job? = null

    val provisioningState: String
        get() = _deviceInfo.value?.optJSONObject("data")?.optString("provisioning") ?: "unknown"
    val deviceId: String?
        get() = _deviceInfo.value?.optJSONObject("data")?.optString("device_id")?.takeIf { it.isNotBlank() }
    val canProvision: Boolean get() = provisioningState == "unprovisioned" && !_authenticated.value
    val hasLocalOwnerKey: Boolean get() = deviceId?.let(credentials::hasCredential) == true

    fun scan() = ble.startScan() // Call after Android runtime permissions are granted.
    fun stopScan() = ble.stopScan()

    fun connect(device: BleManager.DiscoveredDevice) {
        if (_busy.value) return
        activeJob = viewModelScope.launch {
            _busy.value = true
            _message.value = null
            try {
                resetControllerData()
                if (!ble.connect(device)) {
                    _message.value = "Could not connect to ${device.name}"
                    return@launch
                }
                val info = ble.getDeviceInfo()
                if (!info.optBoolean("ok")) error(info.optString("error", "Identity request failed"))
                val data = info.optJSONObject("data") ?: error("Missing controller identity")
                if (data.optInt("protocol", -1) != 1) error("Unsupported controller protocol")
                _deviceInfo.value = info
                when (data.optString("provisioning")) {
                    "unprovisioned" -> _message.value = "Controller is unprovisioned. Tap Set Up to claim it."
                    "provisioned" -> {
                        if (hasLocalOwnerKey) authenticateInternal()
                        else _message.value = "Owned by another phone or missing local credential."
                    }
                    "locked_error" -> _message.value = "Ownership file needs recovery through Thonny."
                    else -> _message.value = "Unknown provisioning state."
                }
            } catch (e: Exception) {
                _message.value = e.message ?: "Connection failed"
                ble.disconnect()
            } finally { _busy.value = false }
        }
    }

    /** Explicit user action only. Never provision on scan or connect. */
    fun provision() = runAction {
        check(canProvision) { "Controller is not available for provisioning" }
        val id = requireNotNull(deviceId)
        val result = auth.provision(id)
        requireSuccess(result)
        _message.value = "Ownership created. Authenticating..."
        refreshIdentity()
        authenticateInternal()
    }

    fun authenticate() = runAction { authenticateInternal() }

    private suspend fun authenticateInternal() {
        val id = requireNotNull(deviceId) { "No controller selected" }
        val result = auth.authenticate(id)
        requireSuccess(result)
        _authenticated.value = true
        _message.value = "Owner authenticated"
        refreshCatalog()
        startPollingIfNeeded()
    }

    private suspend fun refreshIdentity() {
        _deviceInfo.value = ble.getDeviceInfo().also(::requireSuccess)
    }

    fun refreshAll() = runAction {
        check(_authenticated.value) { "Authenticate first" }
        refreshCatalog()
    }

    private suspend fun refreshCatalog() {
        _capabilities.value = repository.capabilities().also(::requireSuccess).optJSONObject("data")
        _settings.value = repository.settings().also(::requireSuccess).optJSONObject("data")
        _effects.value = repository.effects().also(::requireSuccess).optJSONObject("data")
        _status.value = repository.status().also(::requireSuccess).optJSONObject("data")
    }

    fun refreshStatus() = runAction {
        check(_authenticated.value)
        _status.value = repository.status().also(::requireSuccess).optJSONObject("data")
    }

    fun setSetting(key: String, value: Any) = runAction {
        check(_authenticated.value)
        requireSuccess(repository.setSetting(key, value))
        _settings.value = repository.settings().also(::requireSuccess).optJSONObject("data")
    }

    fun saveSettings() = runAction { check(_authenticated.value); requireSuccess(repository.saveSettings()) }
    fun reloadSettings() = runAction {
        check(_authenticated.value)
        requireSuccess(repository.reloadSettings())
        _settings.value = repository.settings().also(::requireSuccess).optJSONObject("data")
    }
    fun selectEffect(
        category: String,
        name: String
    ) = runAction {

        check(_authenticated.value) {
            "Authenticate first"
        }

        require(category in listOf(
            "startup",
            "idle",
            "driving"
        ))

        val result = repository.playEffect(
            category,
            name
        )

        requireSuccess(result)

        // Retrieve updated selection settings.
        _settings.value = repository.settings()
            .also(::requireSuccess)
            .optJSONObject("data")

        // Refresh the active effect indicator.
        _status.value = repository.status()
            .also(::requireSuccess)
            .optJSONObject("data")
    }

    fun startDemo() = runAction { check(_authenticated.value); requireSuccess(repository.startDemo()) }
    fun stopDemo() = runAction { check(_authenticated.value); requireSuccess(repository.stopDemo()) }
    fun nextDemo() = runAction { check(_authenticated.value); requireSuccess(repository.nextDemo()) }
    fun reboot() = runAction {
        check(_authenticated.value)
        requireSuccess(repository.reboot())

        _message.value = "Controller rebooting..."

        _authenticated.value = false
        pollJob?.cancel()

        ble.disconnect()
    }


    /** UI shows AlertDialog only when this flag is true. */
    fun requestReleaseOwnership() { if (_authenticated.value) _showReleaseWarning.value = true }
    fun cancelReleaseOwnership() { _showReleaseWarning.value = false }
    fun confirmReleaseOwnership() = runAction {
        check(_showReleaseWarning.value && _authenticated.value) { "Release not confirmed" }
        _showReleaseWarning.value = false
        val id = requireNotNull(deviceId)
        // ESP deletes ble_owner.json and disconnects after acknowledging.
        requireSuccess(auth.release(id))
        _message.value = "Ownership released. Controller is unprovisioned."
        _authenticated.value = false
        pollJob?.cancel()
        // Keep message visible while returning to Devices.
        ble.disconnect()
        _deviceInfo.value = null
    }

    /** Called by dashboard lifecycle, not continuously by the BLE transport. */
    fun setDashboardVisible(visible: Boolean) {
        _dashboardVisible.value = visible
        if (visible) startPollingIfNeeded() else { pollJob?.cancel(); pollJob = null }
    }

    private fun startPollingIfNeeded() {
        if (!_dashboardVisible.value || !_authenticated.value || pollJob?.isActive == true) return
        pollJob = viewModelScope.launch {
            while (_dashboardVisible.value && _authenticated.value &&
                ble.connectionState.value == BleManager.ConnectionState.READY) {
                delay(5000)
                if (_busy.value) continue
                try {
                    _status.value = repository.status().also(::requireSuccess).optJSONObject("data")
                } catch (e: Exception) {
                    _message.value = "Status refresh failed: ${e.message}"
                    break
                }
            }
        }
    }

    private fun requireSuccess(result: JSONObject) {
        if (!result.optBoolean("ok", false))
            error(result.optString("error", "Controller rejected command"))
    }

    private fun runAction(block: suspend () -> Unit) {
        if (_busy.value) return
        activeJob = viewModelScope.launch {
            _busy.value = true
            try { block() }
            catch (e: Exception) { _message.value = e.message ?: "Controller request failed" }
            finally { _busy.value = false }
        }
    }

    private fun resetControllerData() {
        pollJob?.cancel(); pollJob = null
        _authenticated.value = false
        _deviceInfo.value = null
        _capabilities.value = null
        _settings.value = null
        _effects.value = null
        _status.value = null
        _showReleaseWarning.value = false
    }

    fun disconnect() {
        activeJob?.cancel()
        resetControllerData()
        ble.disconnect()
    }

    override fun onCleared() {
        disconnect()
        ble.close()
        super.onCleared()
    }
}
