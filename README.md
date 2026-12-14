# EPT Tech LPG Level Sensor for Home Assistant

<!-- ha-marketplace:exclude-start -->
[![Open Marketplace Repository on My Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ArnyminerZ&repository=ha-ept-lpg-level-sensor&category=integration)
[![Add Integration to My Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ept_lpg_level_sensor)
<!-- ha-marketplace:exclude-end -->

A custom Home Assistant integration that connects to the **EPT Tech LPG-2412 BLE Level Sensor** via Bluetooth. 

This integration is designed to work out-of-the-box with any Bluetooth adapters or **ESPHome Bluetooth proxies** in your Home Assistant installation. It operates in a battery-friendly manner by connecting to the sensor, reading the data, and immediately disconnecting.

> [!NOTE]
> **Disclaimer:** this project has been generated mainly by AI. Even though it has been reviewed and tested by a professional programmer, I feel like it's important to disclose this fact.

> [!WARNING]
> **No warranty and no safety use.** This integration is provided "as is", without warranty of any kind, express or implied. Readings may be inaccurate, delayed or unavailable (for example due to Bluetooth issues, a flat battery or software bugs). **Do not use it for safety or security control**, such as leak, fire or gas detection, or to decide whether a tank is safe to use or transport. Gases such as LPG are flammable, explosive and dangerous. Always rely on certified detectors and follow your supplier's and local safety regulations. Use it at your own risk; the author is not liable for any damage or injury.

---

## Features

- **Direct BLE Connection**: Communicates over Bluetooth Low Energy with automatic routing via Home Assistant's central bluetooth stack.
- **Proxy Friendly**: Does not hold persistent connections, freeing up BLE proxy connection slots and conserving the sensor's battery.
- **Physical Shape Conversion**: Automatically calculates volume and percentage using configurable physical tank profiles.
  - **Vertical Cylinder / Linear**: Linear scaling of remaining volume based on fill level height.
  - **Horizontal Cylinder (Dome/Bullet Tanks)**: Mathematical segment computation to accurately reflect non-linear volume changes as liquid levels change.
- **Entities Exposed**:
  - **Liquid Level** (`cm`)
  - **LPG Remaining** (configurable unit: `L`, `kg`, `gal`, `%`)
  - **LPG Percentage** (`%`)
  - **Signal Strength (RSSI)** (`dBm`)
  - **Raw Time of Flight** (diagnostic, disabled by default)
- **Localizations**: Available in English, Spanish (`es`), and Catalan (`ca`).

---

<!-- ha-marketplace:exclude-start -->
## Installation

### Via the Marketplace (Recommended)

Starting with Home Assistant **2026.11**, HACS is built into Home Assistant as the **Marketplace**.

1. Click the **Open Marketplace Repository on My Home Assistant** badge above, or add this repository manually:
   - Go to **Settings > Marketplace**.
   - Click the **3 dots** in the top right corner and select **Custom repositories**.
   - Enter the URL of this repository.
   - Select **Integration** as the Category.
   - Click **Add**.
2. Search for "EPT Tech LPG Level Sensor" in the Marketplace and install it.
3. Restart Home Assistant.

### Via HACS (Home Assistant before 2026.11)

On versions previous to 2026.11 the Marketplace does not exist, so use [HACS](https://hacs.xyz/) (Home Assistant Community Store) instead.

1. Ensure HACS is installed in your Home Assistant instance.
2. Add this repository as a custom repository in HACS (or use the badge above).
   - Go to **HACS > Integrations**.
   - Click the **3 dots** in the top right corner and select **Custom repositories**.
   - Enter the URL of this repository.
   - Select **Integration** as the Category.
   - Click **Add**.
3. Search for "EPT Tech LPG Level Sensor" in HACS and install it.
4. Restart Home Assistant.

### Manual Installation

1. Download the latest release of this repository.
2. Copy the `custom_components/ept_lpg_level_sensor/` folder into your Home Assistant's `config/custom_components/` directory.
3. Restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

---

## Configuration

1. In Home Assistant, navigate to **Settings** -> **Devices & Services**.
2. Click **+ Add Integration** in the bottom right corner.
3. Search for **EPT Tech LPG Level Sensor** and click to begin setup.
4. If the sensor is broadcasting and nearby, select it from the list. Otherwise, select **Manually enter MAC address** and enter the sensor's MAC address (e.g. `E8:FA:8C:8A:2F:10`).
5. Configure the tank properties in the second step:
   - **Tank Shape**: Select *Vertical Cylinder / Linear* or *Horizontal Cylinder*.
   - **Total Tank Capacity**: The maximum quantity of LPG the tank holds (e.g., `100`).
   - **Unit of Capacity**: The unit to display for remaining volume (e.g., `L`, `kg`, `gal`, `%`).
   - **Tank Height / Diameter (cm)**: The total height (for vertical) or diameter (for horizontal) of the tank.
   - **Minimum Level (0% Capacity) (cm)**: The level at which the tank is considered empty (accounts for sensor dead-zones).
   - **Maximum Level (100% Capacity) (cm)**: The level at which the tank is considered full (e.g. 80% maximum filling limit for safety).
   - **Update Interval (minutes)**: How often the integration connects to the sensor to poll for updates (default: 10 minutes).

### Adjusting Tank Configuration Later

To change any dimensions, units, shape, or the update interval after setup:
1. Go to **Settings** -> **Devices & Services** -> **EPT Tech LPG Level Sensor**.
2. Click **Configure**.
3. Modify the parameters and submit. The changes will be applied instantly to all entities.
