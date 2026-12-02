<?php

/*
 * SPDX-License-Identifier: BSD-2-Clause
 * Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
 * Origin: os-whoisonline (https://github.com/AbdelmonemAwad/os-whoisonline). Any copy, port,
 * translation or rewrite of this file, by any person or tool, must keep these lines and the
 * BSD-2-Clause licence text; removing them infringes the author's copyright.
 */

namespace OPNsense\WhoIsOnline;

use OPNsense\Core\Config;

/**
 * The names OPNsense's configuration gives where the sessions run, read from the services' own models by
 * the keys each service's own controller uses (settled point 1: the collector reads the sessions, the
 * controller adds the names):
 *
 *   portal     a zone's description by its number            (CaptivePortal/Api/SessionController, zones)
 *   openvpn    a server instance's description by its uuid, a legacy server's by its vpnid
 *                                                             (OpenVPN/Api/ServiceController, getConfigs)
 *   ipsec      a connection's description by its uuid, a legacy phase 1's by its ikeid
 *                                                             (IPsec/Api/SessionsController, searchPhase1)
 *   wireguard  an instance's name by its interface, and a peer's by the interface and its public key
 *                                                             (Wireguard/Api/ServiceController, show)
 *
 * Only for the services the user may see. A model that cannot be read gives no names - each session is
 * named by its key then - and never stops the page.
 */
class Names
{
    /**
     * @param array $services the services the user may see (Sessions::visible())
     * @return array {service: {key: name}}, WireGuard's as {'if': {interface: name}, 'peer': {"if-key": name}}
     */
    public static function read($services)
    {
        $out = [];
        foreach ((array)$services as $service) {
            if (!in_array($service, ['portal', 'openvpn', 'ipsec', 'wireguard'], true)) {
                continue;
            }
            try {
                $out[$service] = self::$service();
            } catch (\Throwable $e) {
                $out[$service] = [];
            }
        }
        return $out;
    }

    public static function portal()
    {
        $out = [];
        foreach ((new \OPNsense\CaptivePortal\CaptivePortal())->zones->zone->iterateItems() as $zone) {
            $out[(string)$zone->zoneid] = (string)$zone->description;
        }
        return $out;
    }

    public static function openvpn()
    {
        $out = [];
        $config = Config::getInstance()->object();
        if (!empty($config->openvpn->{'openvpn-server'})) {
            foreach ($config->openvpn->{'openvpn-server'} as $server) {
                if (!empty((string)$server->vpnid)) {
                    $out[(string)$server->vpnid] = (string)$server->description;
                }
            }
        }
        foreach ((new \OPNsense\OpenVPN\OpenVPN())->Instances->Instance->iterateItems() as $uuid => $instance) {
            if ((string)$instance->role == 'server') {
                $out[$uuid] = (string)$instance->description;
            }
        }
        return $out;
    }

    public static function ipsec()
    {
        $out = [];
        $config = Config::getInstance()->object();
        if (!empty($config->ipsec->phase1)) {
            foreach ($config->ipsec->phase1 as $phase1) {
                if (!empty((string)$phase1->ikeid)) {
                    $out[(string)$phase1->ikeid] = (string)$phase1->descr;
                }
            }
        }
        foreach ((new \OPNsense\IPsec\Swanctl())->Connections->Connection->iterateItems() as $uuid => $connection) {
            $out[$uuid] = (string)$connection->description;
        }
        return $out;
    }

    public static function wireguard()
    {
        $peers = [];
        foreach ((new \OPNsense\Wireguard\Client())->clients->client->iterateItems() as $uuid => $client) {
            $peers[$uuid] = ['name' => (string)$client->name, 'pubkey' => (string)$client->pubkey];
        }
        $out = ['if' => [], 'peer' => []];
        foreach ((new \OPNsense\Wireguard\Server())->servers->server->iterateItems() as $server) {
            $if = (string)$server->interface;
            $out['if'][$if] = (string)$server->name;
            foreach (explode(',', (string)$server->peers) as $uuid) {
                if (!empty($peers[$uuid])) {
                    $out['peer'][$if . '-' . $peers[$uuid]['pubkey']] = $peers[$uuid]['name'];
                }
            }
        }
        return $out;
    }
}
