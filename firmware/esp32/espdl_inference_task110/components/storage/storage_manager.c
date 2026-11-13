/**
 * Storage Manager Implementation for ESP-IDF
 * SD card file operations for camera images
 * Based on verified camera_capture implementation
 */

#include "storage_manager.h"
#include "esp_log.h"
#include "esp_vfs_fat.h"
#include "driver/sdmmc_host.h"
#include "sdmmc_cmd.h"
#include "sys/stat.h"

static const char *TAG = "storage_manager";

#define MOUNT_POINT "/sdcard"

// Keyestudio MB0184 onboard microSD slot (1-bit SDMMC)
static const gpio_num_t kSdClk = GPIO_NUM_39;
static const gpio_num_t kSdCmd = GPIO_NUM_38;
static const gpio_num_t kSdD0 = GPIO_NUM_40;

static bool s_mounted = false;
static sdmmc_card_t *s_card = NULL;

/**
 * @brief Normalize an SD card path ensuring exactly one MOUNT_POINT prefix and detecting truncation.
 *
 * Handles paths with or without leading MOUNT_POINT or leading slashes:
 * - "/sdcard/plant_ai/images/insp_000.jpg" -> "/sdcard/plant_ai/images/insp_000.jpg"
 * - "/plant_ai/images/insp_000.jpg"        -> "/sdcard/plant_ai/images/insp_000.jpg"
 * - "plant_ai/images/insp_000.jpg"         -> "/sdcard/plant_ai/images/insp_000.jpg"
 *
 * @param dst Destination buffer.
 * @param dst_sz Size of destination buffer.
 * @param src Input file path.
 * @return esp_err_t ESP_OK on success, ESP_ERR_INVALID_SIZE if truncated, ESP_ERR_INVALID_ARG on NULL.
 */
static esp_err_t normalize_sd_path(char *dst, size_t dst_sz, const char *src)
{
    if (!dst || dst_sz == 0 || !src) {
        return ESP_ERR_INVALID_ARG;
    }

    int ret = 0;
    const size_t mount_len = strlen(MOUNT_POINT);

    if (strncmp(src, MOUNT_POINT "/", mount_len + 1) == 0) {
        ret = snprintf(dst, dst_sz, "%s", src);
    } else if (strcmp(src, MOUNT_POINT) == 0) {
        ret = snprintf(dst, dst_sz, "%s", MOUNT_POINT);
    } else if (src[0] == '/') {
        ret = snprintf(dst, dst_sz, "%s%s", MOUNT_POINT, src);
    } else {
        ret = snprintf(dst, dst_sz, "%s/%s", MOUNT_POINT, src);
    }

    if (ret < 0 || (size_t)ret >= dst_sz) {
        ESP_LOGE(TAG, "Path buffer truncated: path exceeded %zu bytes (needed %d bytes for '%s')", dst_sz, ret, src);
        return ESP_ERR_INVALID_SIZE;
    }

    return ESP_OK;
}

esp_err_t storage_manager_init(void)
{
    if (s_mounted) {
        ESP_LOGW(TAG, "SD card already mounted");
        return ESP_OK;
    }

    ESP_LOGI(TAG, "Initializing SD card...");
    ESP_LOGI(TAG, "Pins: CLK=%d CMD=%d D0=%d (1-bit SDMMC)", kSdClk, kSdCmd, kSdD0);

    sdmmc_host_t host = SDMMC_HOST_DEFAULT();
    host.max_freq_khz = SDMMC_FREQ_DEFAULT;

    sdmmc_slot_config_t slot = SDMMC_SLOT_CONFIG_DEFAULT();
    slot.clk = kSdClk;
    slot.cmd = kSdCmd;
    slot.d0 = kSdD0;
    slot.width = 1;
    slot.flags = 0;

    esp_vfs_fat_mount_config_t mount_config = {};
    mount_config.format_if_mount_failed = false;
    mount_config.max_files = 5;
    mount_config.allocation_unit_size = 0;
    mount_config.disk_status_check_enable = false;
    mount_config.use_one_fat = false;

    esp_err_t err = esp_vfs_fat_sdmmc_mount(MOUNT_POINT, &host, &slot, &mount_config, &s_card);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "SD mount at %s failed: %s (no card inserted or not FAT32)", MOUNT_POINT, esp_err_to_name(err));
        return err;
    }

    s_mounted = true;

    ESP_LOGI(TAG, "SD card mounted at %s", MOUNT_POINT);
    sdmmc_card_print_info(stdout, s_card);

    ESP_LOGI(TAG, "Free space available on SD card");

    return ESP_OK;
}

void storage_manager_deinit(void)
{
    if (s_mounted) {
        esp_vfs_fat_sdcard_unmount(MOUNT_POINT, s_card);
        s_mounted = false;
        s_card = NULL;
        ESP_LOGI(TAG, "SD card unmounted");
    }
}

esp_err_t storage_manager_save_file(const char* filename, const uint8_t* data, size_t size)
{
    if (!s_mounted) {
        ESP_LOGE(TAG, "SD card not mounted");
        return ESP_ERR_INVALID_STATE;
    }

    if (!filename || !data || size == 0) {
        ESP_LOGE(TAG, "Invalid parameters");
        return ESP_ERR_INVALID_ARG;
    }

    // Construct normalized full path with truncation detection
    char path[256];
    esp_err_t path_err = normalize_sd_path(path, sizeof(path), filename);
    if (path_err != ESP_OK) {
        return path_err;
    }

    ESP_LOGI(TAG, "Saving file to %s (%zu bytes)", path, size);

    // Check if file already exists
    struct stat st;
    if (stat(path, &st) == 0) {
        ESP_LOGW(TAG, "File already exists, will overwrite: %s", path);
        remove(path);
    }

    // Open file for writing
    FILE* f = fopen(path, "wb");
    if (!f) {
        ESP_LOGE(TAG, "Failed to open file for writing: %s", path);
        return ESP_FAIL;
    }

    // Write data
    size_t written = fwrite(data, 1, size, f);
    fclose(f);

    if (written != size) {
        ESP_LOGE(TAG, "Write failed: expected %zu bytes, wrote %zu bytes", size, written);
        remove(path);
        return ESP_FAIL;
    }

    // Verify file size
    struct stat verify_st;
    if (stat(path, &verify_st) != 0) {
        ESP_LOGE(TAG, "Cannot verify saved file: %s", path);
        return ESP_FAIL;
    }

    if (verify_st.st_size != (off_t)size) {
        ESP_LOGE(TAG, "File size mismatch: expected %zu bytes, file is %ld bytes", size, (long)verify_st.st_size);
        remove(path);
        return ESP_FAIL;
    }

    ESP_LOGI(TAG, "File saved successfully: %s (%zu bytes)", path, size);
    return ESP_OK;
}

esp_err_t storage_manager_save_jpeg(const char* filename, const uint8_t* data, size_t size)
{
    return storage_manager_save_file(filename, data, size);
}

esp_err_t storage_manager_read_file(const char* filename, uint8_t** out_data, size_t* out_size)
{
    if (!s_mounted) {
        ESP_LOGE(TAG, "SD card not mounted");
        return ESP_ERR_INVALID_STATE;
    }

    if (!filename || !out_data || !out_size) {
        ESP_LOGE(TAG, "Invalid parameters");
        return ESP_ERR_INVALID_ARG;
    }

    // Construct normalized full path with truncation detection
    char path[256];
    esp_err_t path_err = normalize_sd_path(path, sizeof(path), filename);
    if (path_err != ESP_OK) {
        return path_err;
    }

    // Get file size
    struct stat st;
    if (stat(path, &st) != 0) {
        ESP_LOGE(TAG, "File not found: %s", path);
        return ESP_ERR_NOT_FOUND;
    }

    size_t file_size = (size_t)st.st_size;
    ESP_LOGI(TAG, "Reading file %s (%zu bytes)", path, file_size);

    // Allocate buffer
    uint8_t* data = (uint8_t*)malloc(file_size);
    if (!data) {
        ESP_LOGE(TAG, "Failed to allocate buffer for file read");
        return ESP_ERR_NO_MEM;
    }

    // Open file for reading
    FILE* f = fopen(path, "rb");
    if (!f) {
        ESP_LOGE(TAG, "Failed to open file for reading: %s", path);
        free(data);
        return ESP_FAIL;
    }

    // Read data
    size_t read = fread(data, 1, file_size, f);
    fclose(f);

    if (read != file_size) {
        ESP_LOGE(TAG, "Read failed: expected %zu bytes, read %zu bytes", file_size, read);
        free(data);
        return ESP_FAIL;
    }

    *out_data = data;
    *out_size = file_size;

    ESP_LOGI(TAG, "File read successfully: %s (%zu bytes)", path, file_size);
    return ESP_OK;
}

esp_err_t storage_manager_file_exists(const char* filename)
{
    if (!s_mounted) {
        return ESP_ERR_INVALID_STATE;
    }

    char path[256];
    esp_err_t path_err = normalize_sd_path(path, sizeof(path), filename);
    if (path_err != ESP_OK) {
        return path_err;
    }

    struct stat st;
    return (stat(path, &st) == 0) ? ESP_OK : ESP_ERR_NOT_FOUND;
}

esp_err_t storage_manager_get_file_size(const char* filename, size_t* out_size)
{
    if (!s_mounted || !out_size) {
        return ESP_ERR_INVALID_ARG;
    }

    char path[256];
    esp_err_t path_err = normalize_sd_path(path, sizeof(path), filename);
    if (path_err != ESP_OK) {
        return path_err;
    }

    struct stat st;
    if (stat(path, &st) != 0) {
        return ESP_ERR_NOT_FOUND;
    }

    *out_size = (size_t)st.st_size;
    return ESP_OK;
}

uint64_t storage_manager_get_free_space(void)
{
    if (!s_mounted || !s_card) {
        return 0;
    }

    // ESP-IDF 5.5.6 changed the structure - use sector count * sector size
    uint64_t total_sectors = s_card->csd.capacity;
    uint64_t sector_size = 512; // Standard SD card sector size
    return total_sectors * sector_size;
}

uint64_t storage_manager_get_total_space(void)
{
    if (!s_mounted || !s_card) {
        return 0;
    }

    // ESP-IDF 5.5.6 changed the structure
    uint64_t total_sectors = s_card->csd.capacity;
    uint64_t sector_size = 512;
    return total_sectors * sector_size;
}

bool storage_manager_is_mounted(void)
{
    return s_mounted;
}
