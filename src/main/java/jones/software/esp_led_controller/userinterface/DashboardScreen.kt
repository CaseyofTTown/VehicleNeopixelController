package jones.software.esp_led_controller.userinterface

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.*
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.pulltorefresh.rememberPullToRefreshState
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import jones.software.esp_led_controller.viewmodel.ControllerViewModel

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DashboardScreen(
    viewModel: ControllerViewModel,
    contentPadding: PaddingValues
) {

    val status by viewModel.status.collectAsStateWithLifecycle()
    val busy by viewModel.busy.collectAsStateWithLifecycle()

    val pullState = rememberPullToRefreshState()

    PullToRefreshBox(
        isRefreshing = busy,
        state = pullState,
        onRefresh = {
            viewModel.refreshStatus()
        }
    ) {

        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {

            item {

                StatusCard(status)

            }

            item {

                HealthCard(status)

            }

            item {

                PowerCard(status)

            }

            item {

                QuickActionsCard(
                    status = status,
                    busy = busy,
                    onRefresh = {
                        viewModel.refreshStatus()
                    },
                    onStartDemo = {
                        viewModel.startDemo()
                    },
                    onStopDemo = {
                        viewModel.stopDemo()
                    }
                )

            }
        }
    }

}
