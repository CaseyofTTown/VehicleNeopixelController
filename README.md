# VehicleNeopixelController
Open-source ESP32-S3 automotive LED controller featuring 8 configurable outputs, BLE control, customizable animations, intelligent power budgeting, and authenticated commands.

Application is designed to be ran alongside an ESP32-S3 dev board with an MPU-6050 breakout board for motion detection as well as 2 SN74AHCT125N 14-pin level shifters (unless you dont want 8 outputs and then you can use 1 and only enable the first 4 gpio's in the settings manager and json document).

For my project I cut a 300 LED, 16' roll into 5 60-LED strips. Each of those has a 5V+ and Ground line as well as a data line going to the corresponding output on the level shifter. The mpu6050 is powered by the 3v out line on the esp32s3 which gets its power from the 5v rail on the perfboard. 

Upon installing and running the program, the neopixels will not activate until you go into settings manager and tell it how many LEDs are on each GPIO. There is a power manager which attempts to regulate the power to 4amps overall so that it wouldn't burn out the 5v 5a buck converter that powers my setup. 

When the android application attempts to pair to it for the first time, the app shares a secret with the esp32 and the esp32 will then store that secret. Once this provisioning is complete, the microcontroller will ignore any other inbound connections from other devices, keeping your setup secure. The android app has a button to release this provisioning, or you can open the microcontroller up in Thonny and manually delete the bleprovisioning json. 

I initially considered allowing OTA updates in order to remotely upload new animations however I decided to pause on that in the interest of time saving. I recommend 3d printing a housing that leaves an opening for the usb flashing port on the board for later modifications. 
