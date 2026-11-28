<?php
/** Check installed security floors before the host helper enables a public origin. */
if ( ! defined( 'WP_CLI' ) || ! WP_CLI ) {
	exit( 1 );
}

require_once __DIR__ . '/guard.php';
require_once ABSPATH . 'wp-admin/includes/plugin.php';

$woocommerce = 'woocommerce/woocommerce.php';
$file        = WP_PLUGIN_DIR . '/' . $woocommerce;
$version     = is_readable( $file ) ? get_file_data( $file, array( 'version' => 'Version' ) )['version'] : '';
if ( version_compare( get_bloginfo( 'version' ), '7.1.5', '<' )
	|| ! is_plugin_active( $woocommerce ) || version_compare( $version, '11.3.1', '<' )
	|| version_compare( get_option( 'woocommerce_db_version', '0' ), '11.3.1', '<' ) ) {
	WP_CLI::error( 'Public HTTPS requires the installed November core and WooCommerce security updates, including the WooCommerce database update. See the maintenance report.' );
}
