package jones.software.esp_led_controller.ble

import android.Manifest
import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.BluetoothStatusCodes
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanFilter
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.annotation.RequiresPermission
import androidx.core.content.ContextCompat
import jones.software.esp_led_controller.ble.bleprotocol.BleProtocol
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withTimeout
import org.json.JSONObject
import kotlin.time.Duration.Companion.milliseconds

/**
 * Android BLE transport for ESP_LED_Controller protocol version 1.
 *
 * Responsibilities: scan, connect, discover GATT, subscribe, serialized writes,
 * and reassemble responses. This class does NOT provision, authenticate,
 * persist owner keys, change lighting settings, or decide when to poll.
 *
 * Call startScan() after Android Bluetooth runtime permissions are granted.
 * A 10-second scan is automatic on entering the Devices screen, not perpetual.
 * Scans nearby BLE devices and displays names containing "LED".
 * GATT discovery verifies whether a selected device supports our protocol.
 * A matching name alone does not establish device identity or ownership.
 * The actual firmware identity is verified by get_device_info after connection.
 *
 * ATT default-MTU compatible protocol:
 * RX: [final flag][up to 19 UTF-8 bytes]
 * TX: [sequence][final flag][up to 18 UTF-8 bytes]
 * One command/response transaction at a time. RX uses WRITE_TYPE_DEFAULT.
 *
 * Note: ESP MicroPython handles one RX packet per ~20ms controller frame.
 * A small inter-write delay prevents its single GATT value buffer from being
 * overwritten before the main loop reads it.
 */
class BleManager(context: Context) {

    data class DiscoveredDevice(
        val address: String,
        val name: String,
        val rssi: Int,
        val device: BluetoothDevice
    )

    enum class ConnectionState {
        DISCONNECTED, CONNECTING, DISCOVERING, SUBSCRIBING, READY, ERROR
    }

    private val appContext = context.applicationContext
    private val adapter: BluetoothAdapter? =
        (appContext.getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager).adapter
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private val transactionMutex = Mutex()

    private val _devices = MutableStateFlow<List<DiscoveredDevice>>(emptyList())
    val discoveredDevices: StateFlow<List<DiscoveredDevice>> = _devices.asStateFlow()

    private val _scanning = MutableStateFlow(false)
    val isScanning: StateFlow<Boolean> = _scanning.asStateFlow()

    private val _connection = MutableStateFlow(ConnectionState.DISCONNECTED)
    val connectionState: StateFlow<ConnectionState> = _connection.asStateFlow()

    private val _error = MutableStateFlow<String?>(null)
    val error: StateFlow<String?> = _error.asStateFlow()

    private val _connectedAddress = MutableStateFlow<String?>(null)
    val connectedAddress: StateFlow<String?> = _connectedAddress.asStateFlow()

    private var gatt: BluetoothGatt? = null
    private var rx: BluetoothGattCharacteristic? = null
    private var tx: BluetoothGattCharacteristic? = null
    private var scanJob: Job? = null
    private var pendingWrite: CompletableDeferred<Int>? = null
    private var pendingDescriptor: CompletableDeferred<Int>? = null
    private var pendingResponse: CompletableDeferred<String>? = null
    private var pendingReady: CompletableDeferred<Unit>? = null
    private var responseAssembler = BleProtocol.ResponseAssembler()

    // Keep these constants aligned with ESP32 BLEManager.
    private val serviceUuid = BleProtocol.SERVICE_UUID
    private val rxUuid = BleProtocol.RX_UUID
    private val txUuid = BleProtocol.TX_UUID
    private val cccdUuid = java.util.UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")

    private val scanCallback = object : ScanCallback() {
        override fun onScanResult(callbackType: Int, result: ScanResult) {
            val name = result.scanRecord?.deviceName ?: return
            //only display devices whose advertised name contains 'LED'
            //discovery filter, not an auth check
            if(!name.contains("LED", ignoreCase = true)){
                return
            }
            val address = result.device.address
            val item = DiscoveredDevice(address, name, result.rssi, result.device)
            _devices.value = (_devices.value.filterNot { it.address == address } + item)
                .sortedByDescending { it.rssi }
        }

        override fun onScanFailed(errorCode: Int) {
            _error.value = "BLE scan failed: $errorCode"
            stopScan()
        }
    }

    private val gattCallback = object : BluetoothGattCallback() {
        @RequiresPermission(Manifest.permission.BLUETOOTH_CONNECT)
        override fun onConnectionStateChange(g: BluetoothGatt, status: Int, newState: Int) {
            if (g !== gatt) return
            if (status == BluetoothGatt.GATT_SUCCESS && newState == BluetoothProfile.STATE_CONNECTED) {
                _connection.value = ConnectionState.DISCOVERING
                if (!g.discoverServices()) fail("GATT service discovery could not start")
            } else if (newState == BluetoothProfile.STATE_DISCONNECTED || status != BluetoothGatt.GATT_SUCCESS) {
                fail("BLE disconnected (status $status)", disconnected = true)
                try { g.close() } catch (_: Exception) { }
                if (gatt === g) gatt = null
            }
        }

        @RequiresPermission(Manifest.permission.BLUETOOTH_CONNECT)
        override fun onServicesDiscovered(g: BluetoothGatt, status: Int) {
            if (g !== gatt) return
            if (status != BluetoothGatt.GATT_SUCCESS) {
                fail("GATT discovery failed: $status")
                return
            }
            val service = g.getService(serviceUuid)
            rx = service?.getCharacteristic(rxUuid)
            tx = service?.getCharacteristic(txUuid)
            if (rx == null || tx == null) {
                fail("This device does not expose ESP LED Controller protocol v1")
                return
            }
            _connection.value = ConnectionState.SUBSCRIBING
            val characteristic = tx!!
            if (!g.setCharacteristicNotification(characteristic, true)) {
                fail("Could not enable TX notifications")
                return
            }
            val descriptor = characteristic.getDescriptor(cccdUuid)
            if (descriptor == null) {
                fail("TX notification descriptor is missing")
                return
            }
            pendingDescriptor = CompletableDeferred()
            val started = if (Build.VERSION.SDK_INT >= 33) {
                g.writeDescriptor(descriptor, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE) ==
                        BluetoothStatusCodes.SUCCESS
            } else {
                @Suppress("DEPRECATION")
                fun legacyWriteDescriptor(): Boolean {
                    descriptor.value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
                    return g.writeDescriptor(descriptor)
                }
                legacyWriteDescriptor()
            }
            if (!started) fail("Could not subscribe to TX notifications")
        }

        override fun onDescriptorWrite(g: BluetoothGatt, descriptor: BluetoothGattDescriptor, status: Int) {
            if (g !== gatt || descriptor.uuid != cccdUuid) return
            pendingDescriptor?.complete(status)
            pendingDescriptor = null
            if (status == BluetoothGatt.GATT_SUCCESS) {
                _connection.value = ConnectionState.READY
                pendingReady?.complete(Unit)
            } else fail("TX notification subscription failed: $status")
        }

        override fun onCharacteristicWrite(g: BluetoothGatt, characteristic: BluetoothGattCharacteristic, status: Int) {
            if (g !== gatt || characteristic.uuid != rxUuid) return
            pendingWrite?.complete(status)
        }

        // New callback gives an immutable copy of the notification payload.
        override fun onCharacteristicChanged(g: BluetoothGatt, characteristic: BluetoothGattCharacteristic, value: ByteArray) {
            if (g === gatt && characteristic.uuid == txUuid) acceptNotification(value)
        }

        @Deprecated("Required for Android 12 and earlier")
        override fun onCharacteristicChanged(g: BluetoothGatt, characteristic: BluetoothGattCharacteristic) {
            if (Build.VERSION.SDK_INT < 33 && g === gatt && characteristic.uuid == txUuid) {
                @Suppress("DEPRECATION")
                fun legacyValue(): ByteArray = characteristic.value?.copyOf() ?: byteArrayOf()
                acceptNotification(legacyValue())
            }
        }
    }

    private fun acceptNotification(bytes: ByteArray) {
        val waiting = pendingResponse ?: return
        try {
            val complete = responseAssembler.accept(bytes)
            if (complete != null) waiting.complete(complete)
        } catch (e: Exception) {
            waiting.completeExceptionally(e)
        }
    }

    private fun fail(message: String, disconnected: Boolean = false) {
        _error.value = message
        _connection.value = if (disconnected) ConnectionState.DISCONNECTED else ConnectionState.ERROR
        pendingReady?.completeExceptionally(IllegalStateException(message))
        pendingWrite?.completeExceptionally(IllegalStateException(message))
        pendingResponse?.completeExceptionally(IllegalStateException(message))
        pendingDescriptor?.completeExceptionally(IllegalStateException(message))
        pendingReady = null
        pendingWrite = null
        pendingResponse = null
        pendingDescriptor = null
        if (disconnected) {
            rx = null
            tx = null
            _connectedAddress.value = null
        }
    }

    private fun scanPermission(): Boolean = if (Build.VERSION.SDK_INT >= 31) {
        ContextCompat.checkSelfPermission(appContext, Manifest.permission.BLUETOOTH_SCAN) == PackageManager.PERMISSION_GRANTED
    } else {
        ContextCompat.checkSelfPermission(appContext, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
    }

    private fun connectPermission(): Boolean = Build.VERSION.SDK_INT < 31 ||
            ContextCompat.checkSelfPermission(appContext, Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED


    fun startScan() {
        if (_scanning.value || _connection.value == ConnectionState.READY) return
        if (!scanPermission()) { _error.value = "Bluetooth scan permission required"; return }
        val scanner = adapter?.takeIf { it.isEnabled }?.bluetoothLeScanner
        if (scanner == null) { _error.value = "Enable Bluetooth before scanning"; return }
        _error.value = null
        _devices.value = emptyList()
        val filters = emptyList<ScanFilter>()
        val settings = ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build()
        try {
            scanner.startScan(
                filters, settings, scanCallback
            )
            _scanning.value = true
            scanJob?.cancel()
            scanJob = scope.launch {
                delay(10_000.milliseconds)
                stopScan()
            }
        } catch (e: Exception) {
            _error.value = "Scan could not start: ${e.message}"
        }
    }

    @SuppressLint("MissingPermission")
    fun stopScan() {
        scanJob?.cancel()
        scanJob = null
        if (_scanning.value && scanPermission()) {
            try { adapter?.bluetoothLeScanner?.stopScan(scanCallback) } catch (_: Exception) { }
        }
        _scanning.value = false
    }

    /** Connect to a user-selected item. READY means subscribed, not authenticated. */
    @SuppressLint("MissingPermission")
    suspend fun connect(item: DiscoveredDevice): Boolean {
        if (!connectPermission()) { _error.value = "Bluetooth connect permission required"; return false }
        stopScan()
        disconnect()
        _error.value = null
        _connection.value = ConnectionState.CONNECTING
        _connectedAddress.value = item.address
        pendingReady = CompletableDeferred()
        return try {
            val ready = pendingReady!!
            gatt = item.device.connectGatt(appContext, false, gattCallback, BluetoothDevice.TRANSPORT_LE)
            withTimeout(15_000.milliseconds) { ready.await() }
            true
        } catch (e: Exception) {
            fail("Connection failed: ${e.message}")
            disconnect()
            false
        } finally {
            pendingReady = null
        }
    }

    /** Send exactly one JSON request, await all response notifications. */
    @SuppressLint("MissingPermission")
    suspend fun request(json: String, timeoutMs: Long = 12_000): String = transactionMutex.withLock {
        check(_connection.value == ConnectionState.READY) { "Controller is not ready" }
        val connection = checkNotNull(gatt)
        val characteristic = checkNotNull(rx)
        val packets = BleProtocol.encodeCommand(json)
        responseAssembler.reset()
        val reply = CompletableDeferred<String>()
        pendingResponse = reply
        try {
            withTimeout(timeoutMs.milliseconds) {
                for (packet in packets) {
                    val writeResult = CompletableDeferred<Int>()
                    pendingWrite = writeResult
                    val started = if (Build.VERSION.SDK_INT >= 33) {
                        connection.writeCharacteristic(characteristic, packet,
                            BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT) ==
                                android.bluetooth.BluetoothStatusCodes.SUCCESS
                    } else {
                        @Suppress("DEPRECATION")
                        fun legacyWrite(): Boolean {
                            characteristic.writeType = BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
                            characteristic.value = packet
                            return connection.writeCharacteristic(characteristic)
                        }
                        legacyWrite()
                    }
                    check(started) { "GATT write could not start" }
                    check(writeResult.await() == BluetoothGatt.GATT_SUCCESS) { "GATT write failed" }
                    pendingWrite = null
                    // ESP process() consumes only one RX packet per controller frame.
                    delay(30.milliseconds)
                }
                reply.await()
            }
        } catch (e: Exception) {
            _error.value = "BLE request failed: ${e.message}"
            // An incomplete request may still be buffered on ESP. Reconnect before retry.
            disconnect()
            throw e
        } finally {
            pendingWrite = null
            pendingResponse = null
            responseAssembler.reset()
        }
    }

    /** Unauthenticated identity probe. Does not provision or claim ownership. */
    suspend fun getDeviceInfo(): JSONObject =
        JSONObject(request("""{"cmd":"get_device_info"}"""))

    @SuppressLint("MissingPermission")
    fun disconnect() {
        stopScan()
        val old = gatt
        gatt = null
        try { old?.disconnect() } catch (_: Exception) { }
        try { old?.close() } catch (_: Exception) { }
        rx = null
        tx = null
        _connectedAddress.value = null
        _connection.value = ConnectionState.DISCONNECTED
        pendingReady?.cancel()
        pendingWrite?.cancel()
        pendingResponse?.cancel()
        pendingDescriptor?.cancel()
        pendingReady = null
        pendingWrite = null
        pendingResponse = null
        pendingDescriptor = null
    }

    fun close() {
        disconnect()
        scope.cancel()
    }
}
