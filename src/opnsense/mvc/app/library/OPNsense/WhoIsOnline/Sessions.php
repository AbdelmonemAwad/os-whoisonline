<?php

/*
 * SPDX-License-Identifier: BSD-2-Clause
 * Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
 * Origin: os-whoisonline (https://github.com/AbdelmonemAwad/os-whoisonline). These lines bind every
 * copy of this file and every work made from it or from any part of it, whole or in excerpt: a
 * port, a translation into any human or programming language, a rewording, a restructuring or a
 * rewrite, and anything an automated system - a machine-learning model, a code or text generator -
 * produces with this file or any part of it as its input. Each such work keeps these lines and the
 * BSD-2-Clause licence text, as the licence's first condition requires. Removing, shortening or
 * rewording these lines, or presenting such a work without them, infringes the author's copyright.
 */

namespace OPNsense\WhoIsOnline;

/**
 * The collector's answer (scripts/whoisonline/sessions.py, through configd) as the page may show it to the
 * user asking. configd reads every service as root, so a session goes only to a user who may open its
 * service's own page, by OPNsense's own ACL::isPageAccessible() - user names, addresses and the like, past
 * the services' privileges otherwise - and the Disconnect of a session only to a user who
 * may call its service's own disconnect. A service the user may not open is a card that says so, and
 * nothing of it besides: not its state, not its count.
 *
 * Nothing from the answer is passed on as it came: each field is checked for its form - a session whose
 * service, key or numbers are not in theirs is left out, a text of more than one line or with a control
 * character is left empty - and each link is one of the services' own pages on this firewall.
 */
class Sessions
{
    /**
     * Each service: its own page, whose privilege decides who sees its sessions, and where the page's
     * search is read from the address (#search=, OPNsense 26.7.9's getUrlHash); and the API its own
     * Disconnect calls, whose privilege decides who may disconnect one of them - none for IPsec, whose
     * disconnect ends a whole connection, and WireGuard, which has none.
     */
    const SERVICES = [
        'portal' => ['page' => '/ui/captiveportal/session', 'search' => false,
            'disconnect' => '/api/captiveportal/session/disconnect'],
        'openvpn' => ['page' => '/ui/openvpn/status', 'search' => true,
            'disconnect' => '/api/openvpn/service/kill_session'],
        'ipsec' => ['page' => '/ui/ipsec/sessions', 'search' => true, 'disconnect' => null],
        'wireguard' => ['page' => '/ui/wireguard/diagnostics', 'search' => false, 'disconnect' => null],
    ];
    /* a service's state: running, not running, could not be read - or the captive portal stopped while
       clients it let in still pass, its rules and tables being kept by the stop */
    const STATES = ['running', 'stopped', 'not_running', 'error'];
    const WHY = '/^[a-z_]{1,16}$/D';
    /* what names where a session runs: a zone's number, an instance's uuid or vpnid, an IPsec connection's
       name, a WireGuard interface */
    const WHERE = '/^[A-Za-z0-9._-]{1,64}$/D';
    /* a session's own id, by service: the portal's (base64), an OpenVPN client's real address, an IKE
       session's unique id, a WireGuard peer's public key (base64) */
    const IDS = [
        'portal' => '/^[A-Za-z0-9+\/=]{1,64}$/D',
        'openvpn' => '/^[^\s\'"\\\\]{1,128}$/D',
        'ipsec' => '/^[0-9]{1,20}$/D',
        'wireguard' => '/^[A-Za-z0-9+\/=]{1,64}$/D',
    ];
    /* an address as the services print one: IPv4 or IPv6, with a port, in brackets or with its zone; or a
       network, as a zone's allowed address may be one (the portal's allowedaddresses, a NetworkField) */
    const ADDRESS = '/^[0-9A-Za-z.:\[\]%_-]{0,80}(\/(12[0-8]|1[01][0-9]|[1-9]?[0-9]))?$/D';
    const DETAILS = ['zones', 'servers', 'failed', 'connections', 'instances', 'peers'];

    /**
     * The services whose sessions this user may see, in the page's order
     * @param callable $mayOpen function (string $url): bool - ACL::isPageAccessible for the user
     */
    public static function visible($mayOpen)
    {
        return array_values(array_filter(array_keys(self::SERVICES), function ($service) use ($mayOpen) {
            return (bool)$mayOpen(self::SERVICES[$service]['page']);
        }));
    }

    /**
     * Whether this user may disconnect a session of this service
     */
    public static function mayDisconnect($service, $mayOpen)
    {
        $known = self::SERVICES[$service] ?? null;
        return $known !== null && $known['disconnect'] !== null && (bool)$mayOpen($known['page']) &&
            (bool)$mayOpen($known['disconnect']);
    }

    /**
     * Whether a Disconnect names a session in its service's form: its zone or instance, and its id
     */
    public static function target($service, $where, $id)
    {
        if ($service === 'portal') {
            return preg_match('/^[0-9]{1,3}$/D', $where) === 1 && preg_match(self::IDS['portal'], $id) === 1;
        }
        if ($service === 'openvpn') {
            return preg_match('/^[A-Za-z0-9-]{1,64}$/D', $where) === 1 && preg_match(self::IDS['openvpn'], $id) === 1;
        }
        return false;
    }

    /**
     * What the page shows of the answer: a card for each service and the sessions, both only as this user
     * may see them
     * @param array|null $answer sessions.py's answer
     * @param callable $mayOpen function (string $url): bool - ACL::isPageAccessible for the user
     * @param array $names the names OPNsense's models give: Names::read()
     */
    public static function view($answer, $mayOpen, $names = [])
    {
        $visible = self::visible($mayOpen);
        $sources = [];
        foreach (array_keys(self::SERVICES) as $service) {
            if (!in_array($service, $visible, true)) {
                $sources[] = ['service' => $service, 'state' => 'hidden'];
                continue;
            }
            $source = is_array($answer) && is_array($answer['sources'] ?? null) ? ($answer['sources'][$service] ?? null) : null;
            $sources[] = self::source($service, $source);
        }
        /* whether this user may disconnect a session of each service, asked of the ACL once a service */
        $may = [];
        foreach (array_keys(self::SERVICES) as $service) {
            $may[$service] = in_array($service, $visible, true) && self::mayDisconnect($service, $mayOpen);
        }
        $rows = [];
        $sessions = is_array($answer) && is_array($answer['sessions'] ?? null) ? $answer['sessions'] : [];
        foreach ($sessions as $session) {
            $row = is_array($session) ? self::row($session, $visible, $may, is_array($names) ? $names : []) : null;
            if ($row !== null && !isset($rows[$row['key']])) {
                $rows[$row['key']] = $row;
            }
        }
        $rows = array_values($rows);
        $order = array_flip(array_keys(self::SERVICES));
        usort($rows, function ($a, $b) use ($order) {
            return [$order[$a['service']], strtolower($a['user']), $a['address']] <=>
                [$order[$b['service']], strtolower($b['user']), $b['address']];
        });
        foreach ($rows as $i => &$row) {
            $row['order'] = $i;
        }
        unset($row);
        return [
            'sources' => $sources,
            'rows' => $rows,
            'xgs' => is_array($answer) && !empty($answer['xgs']),
            'selfcheck' => is_array($answer) && in_array($answer['selfcheck'] ?? null, ['off', 'late'], true) ?
                $answer['selfcheck'] : null,
            'time' => is_array($answer) ? (int)($answer['time'] ?? 0) : 0,
        ];
    }

    /**
     * A disconnect's answer as the page may show it: its status, what was done in hardware, how many
     * addresses the zone still lets through; for OpenVPN how the client was ended (by its real address or
     * its common name) and how many clients OpenVPN ended, and why one was refused - a common name other
     * clients of the instance share, which OpenVPN's kill would end them all by, or one it cannot take - or that
     * the self-check has Disconnect switched off; where it failed since the service's own answer could not be
     * read, the cards' word for that and the first line of what came instead
     */
    public static function disconnected($answer)
    {
        if (!is_array($answer)) {
            return ['status' => 'failed'];
        }
        $status = (string)($answer['status'] ?? '');
        $out = ['status' => in_array($status, ['disconnected', 'gone', 'refused', 'failed'], true) ? $status : 'failed'];
        foreach (['dropped', 'released'] as $key) {
            if (array_key_exists($key, $answer)) {
                $value = $answer[$key];
                $out[$key] = is_int($value) ? $value : ($value === 'unknown' ? 'unknown' : null);
            }
        }
        $out['left'] = is_array($answer['left'] ?? null) ? count($answer['left']) : 0;
        if (in_array($answer['by'] ?? null, ['address', 'name'], true)) {
            $out['by'] = $answer['by'];
        }
        if (isset($answer['clients']) && is_int($answer['clients']) && $answer['clients'] >= 0) {
            $out['clients'] = $answer['clients'];
        }
        if ($out['status'] === 'refused' && in_array($answer['why'] ?? null, ['shared', 'name', 'selfcheck'], true)) {
            $out['why'] = $answer['why'];
        }
        if ($out['status'] === 'failed' && in_array($answer['cause'] ?? null, ['timeout', 'unreadable'], true)) {
            $out['why'] = $answer['cause'];
            $said = self::line($answer['text'] ?? '', 120);
            if ($said !== '') {
                $out['text'] = $said;
            }
        }
        return $out;
    }

    /**
     * One card's reading: its state, why, the first line of what the service said, its count, and how
     * many zones, instances or connections it has
     */
    private static function source($service, $source)
    {
        if (!is_array($source) || !in_array($source['state'] ?? '', self::STATES, true)) {
            return ['service' => $service, 'state' => 'error', 'why' => 'no_answer', 'count' => 0];
        }
        $out = ['service' => $service, 'state' => $source['state'], 'count' => max(0, (int)($source['count'] ?? 0))];
        $why = (string)($source['why'] ?? '');
        if (preg_match(self::WHY, $why)) {
            $out['why'] = $why;
        }
        $said = self::line($source['text'] ?? '', 120);
        if ($said !== '') {
            $out['text'] = $said;
        }
        foreach (self::DETAILS as $key) {
            if (isset($source[$key]) && is_int($source[$key])) {
                $out[$key] = max(0, $source[$key]);
            }
        }
        return $out;
    }

    /**
     * One session as a row of the grid, or null when it is not one this user may see or not in its form
     * @param array $may {service: whether this user may disconnect its sessions}
     */
    private static function row($session, $visible, $may, $names)
    {
        $service = (string)($session['service'] ?? '');
        if (!in_array($service, $visible, true)) {
            return null;
        }
        $where = (string)($session['where'] ?? '');
        $id = (string)($session['id'] ?? '');
        if (!preg_match(self::WHERE, $where) || !preg_match(self::IDS[$service], $id)) {
            return null;
        }
        $address = (string)($session['address'] ?? '');
        if (!preg_match(self::ADDRESS, $address)) {
            $address = '';
        }
        $user = self::line($session['user'] ?? '', 128);
        $handshake = self::time($session['handshake'] ?? null);
        if ($service === 'wireguard') {
            /* the peer's name from OPNsense's configuration by its interface and key, as VPN: WireGuard:
               Status names it; else the first characters of its key */
            $user = self::line($names['wireguard']['peer'][$where . '-' . $id] ?? '', 128);
            if ($user === '') {
                $user = substr($id, 0, 8) . '…';
            }
        }
        $kind = (string)($session['kind'] ?? '');
        $kind = $service === 'portal' && in_array($kind, ['address', 'mac'], true) ? $kind : '';
        return [
            'key' => $service . ':' . $where . ':' . $id,
            'service' => $service,
            'where' => $where,
            'where_name' => self::where($service, $where, $names),
            'id' => $id,
            'user' => $user,
            'kind' => $kind,
            'address' => $address,
            'since' => self::time($session['since'] ?? null),
            'handshake' => $handshake,
            'bytes_in' => self::count($session['bytes_in'] ?? 0),
            'bytes_out' => self::count($session['bytes_out'] ?? 0),
            'link' => self::link($service, $session),
            /* A zone's allowed address or MAC address is no login but the zone's setting: the portal makes
               its session once, as its background process starts (cp-background-process.py,
               initialize_fixed()), so one disconnected stays out until the portal starts again, and the
               device has no way back meanwhile. It is changed in Services: Captive Portal:
               Administration, and has no Disconnect here. */
            'can_disconnect' => $kind === '' && !empty($may[$service]),
        ];
    }

    /**
     * Where a session runs, by the name OPNsense's configuration gives it: a zone's description, an
     * OpenVPN instance's, an IPsec connection's - its legacy phase 1 by the number in its name, as
     * VPN: IPsec: Status Overview takes it - and a WireGuard instance's name. Its key where there is none.
     */
    private static function where($service, $where, $names)
    {
        if ($service === 'ipsec' && preg_match('/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/D', $where) !== 1) {
            $key = substr(explode('-', $where)[0], 3);
        } else {
            $key = $where;
        }
        $map = $service === 'wireguard' ? ($names['wireguard']['if'] ?? []) : ($names[$service] ?? []);
        $name = is_array($map) ? self::line($map[$key] ?? '', 128) : '';
        return $name !== '' ? $name : $where;
    }

    /**
     * The service's own page for a session, its search set where that page reads one: OpenVPN's by the
     * client's real address, IPsec's by the connection's name
     */
    private static function link($service, $session)
    {
        $known = self::SERVICES[$service];
        if (!$known['search']) {
            return $known['page'];
        }
        $phrase = $service === 'openvpn' ? (string)($session['id'] ?? '') : (string)($session['where'] ?? '');
        return $known['page'] . '#search=' . rawurlencode($phrase);
    }

    /**
     * A text of the answer as one line: valid UTF-8 with no control character, $max characters at most;
     * '' for anything else. PCRE's /u refuses invalid UTF-8 by itself, so no extension is needed.
     */
    private static function line($value, $max)
    {
        if (!is_string($value) && !is_int($value)) {
            return '';
        }
        $value = trim((string)$value);
        if (preg_match('/^[^\x00-\x1F\x7F]*$/uD', $value) !== 1) {
            return '';
        }
        return preg_match('/^.{0,' . (int)$max . '}/us', $value, $found) === 1 ? $found[0] : '';
    }

    private static function time($value)
    {
        return is_int($value) && $value > 0 ? $value : null;
    }

    private static function count($value)
    {
        return is_int($value) && $value > 0 ? $value : 0;
    }
}
