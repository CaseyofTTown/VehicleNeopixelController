package jones.software.esp_led_controller.userinterface

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Bluetooth
import androidx.compose.material.icons.filled.DirectionsCar
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import jones.software.esp_led_controller.ble.BleManager
import jones.software.esp_led_controller.viewmodel.ControllerViewModel

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DevicesScreen(
    viewModel: ControllerViewModel,
    onOpenController: () -> Unit
) {
    val context = LocalContext.current
    val devices by viewModel.discoveredDevices.collectAsStateWithLifecycle()
    val scanning by viewModel.isScanning.collectAsStateWithLifecycle()
    val connectionState by viewModel.connectionState.collectAsStateWithLifecycle()
    val authenticated by viewModel.authenticated.collectAsStateWithLifecycle()
    val message by viewModel.message.collectAsStateWithLifecycle()
    val transportError by viewModel.transportError.collectAsStateWithLifecycle()
    val deviceInfo by viewModel.deviceInfo.collectAsStateWithLifecycle()
    val busy by viewModel.busy.collectAsStateWithLifecycle()

    val blePermissions = remember {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            arrayOf(
                Manifest.permission.BLUETOOTH_SCAN,
                Manifest.permission.BLUETOOTH_CONNECT
            )
        } else {
            arrayOf(
                Manifest.permission.ACCESS_FINE_LOCATION
            )
        }
    }

    val permissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestMultiplePermissions()
    ) { permissions ->
        if (permissions.values.all { it }) {
            viewModel.scan()
        } else {
            Toast.makeText(
                context,
                "Bluetooth permissions are required to scan for your Tundra lights",
                Toast.LENGTH_LONG
            ).show()
        }
    }
    LaunchedEffect(Unit) {

        val allGranted = blePermissions.all { permission ->
            ContextCompat.checkSelfPermission(
                context,
                permission
            ) == PackageManager.PERMISSION_GRANTED
        }

        if (allGranted) {
            viewModel.scan()
        } else {
            permissionLauncher.launch(blePermissions)
        }
    }

    LaunchedEffect(connectionState, authenticated) {
        if (
            connectionState == BleManager.ConnectionState.READY &&
            authenticated
        ) {
            onOpenController()
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("ESP32-S3 LED Controller")
                        Text(
                            text = "Developed by Casey Jones",
                            style = MaterialTheme.typography.labelSmall
                        )
                    }
                }
            )
        }
    ) { padding ->

        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {

            item {
                ControllerStatusCard(
                    connectionState = connectionState,
                    authenticated = authenticated
                )
            }
            if (deviceInfo != null) {
                item {
                    val info = deviceInfo!!.optJSONObject("data")

                    Card(
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Text(
                                text = info?.optString("device_id")
                                    ?: "Unknown Controller",
                                style = MaterialTheme.typography.titleMedium
                            )

                            StatusRow(
                                "Ownership",
                                info?.optString("provisioning") ?: "Unknown"
                            )
                        }
                    }
                }
            }

            item {
                OutlinedButton(
                    onClick = {
                        if (scanning) {
                            viewModel.stopScan()
                        } else {
                            val allGranted = blePermissions.all { permission ->
                                ContextCompat.checkSelfPermission(context, permission) ==
                                        PackageManager.PERMISSION_GRANTED
                            }
                            if (allGranted) {
                                viewModel.scan()
                            } else {
                                permissionLauncher.launch(blePermissions)
                            }
                        }
                    },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        if (scanning)
                            "Stop Scan"
                        else
                            "Scan For Controllers"
                    )
                }
            }

            if (!transportError.isNullOrBlank()) {
                item {
                    Card(
                        colors = CardDefaults.cardColors(
                            containerColor = MaterialTheme.colorScheme.errorContainer
                        ),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = transportError!!,
                            color = MaterialTheme.colorScheme.onErrorContainer,
                            modifier = Modifier.padding(16.dp)
                        )
                    }
                }
            }

            if (!message.isNullOrBlank()) {
                item {
                    Card(
                        colors = CardDefaults.cardColors(
                            containerColor = MaterialTheme.colorScheme.surfaceVariant
                        ),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = message!!,
                            modifier = Modifier.padding(16.dp)
                        )
                    }
                }
            }

            if (deviceInfo != null && viewModel.canProvision) {
                item {
                    Button(
                        onClick = { viewModel.provision() },
                        enabled = !busy,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(if (busy) "Setting Up..." else "Set Up Controller")
                    }
                }
            }

            item {
                Text(
                    text = "Available Controllers",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
            }

            items(devices) { device ->
                DeviceCard(
                    device = device,
                    enabled = !busy,
                    onConnect = {
                        viewModel.connect(device)
                    }
                )
            }
        }
    }
}

@Composable
private fun ControllerStatusCard(
    connectionState: BleManager.ConnectionState,
    authenticated: Boolean
) {
    Card(
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(
                    imageVector = Icons.Filled.DirectionsCar,
                    contentDescription = null
                )

                Spacer(modifier = Modifier.width(8.dp))

                Text(
                    "Controller Status",
                    style = MaterialTheme.typography.titleLarge
                )
            }

            HorizontalDivider()

            StatusRow(
                "Connection",
                connectionState.name
            )

            StatusRow(
                "Authenticated",
                if (authenticated) "Yes" else "No"
            )
        }
    }
}

@Composable
private fun DeviceCard(
    device: BleManager.DiscoveredDevice,
    enabled: Boolean,
    onConnect: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(16.dp)
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(
                    imageVector = Icons.Filled.Bluetooth,
                    contentDescription = null
                )

                Spacer(modifier = Modifier.width(8.dp))

                Column(
                    modifier = Modifier.weight(1f)
                ) {
                    Text(
                        text = device.name.ifBlank {
                            "Unknown Device"
                        },
                        style = MaterialTheme.typography.titleMedium
                    )

                    Text(
                        text = device.address,
                        style = MaterialTheme.typography.bodySmall
                    )
                }

                Button(
                    onClick = onConnect,
                    enabled = enabled
                ) {
                    Text("Connect")
                }
            }
        }
    }
}

@Composable
fun StatusRow(
    label: String,
    value: String
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(label)

        Text(
            text = value,
            fontWeight = FontWeight.SemiBold
        )
    }
}
