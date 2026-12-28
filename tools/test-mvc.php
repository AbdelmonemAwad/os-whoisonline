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
 *
 * The page's API (controllers/OPNsense/WhoIsOnline/Api/SessionsController.php) and what it hands out
 * (library/OPNsense/WhoIsOnline/Sessions.php, Names.php), run as OPNsense runs them, with stand-ins for
 * what they reach of OPNsense: ApiControllerBase - the request, the user, the grid's search, which here
 * applies the filter it is given - configd (Backend), the configuration (Config), the four services'
 * models (CaptivePortal, OpenVPN, Swanctl, the WireGuard Client and Server), and ACL, whose
 * isPageAccessible() matches a URL against a user's patterns with OPNsense 26.7's own urlMatch() and
 * the patterns of the services' own ACL files at 26.7.9.
 *
 * The collector's answer is tools/fixtures/sessions-answer.json, which tools/test-sessions.py checks is
 * the collector's own on the recorded answers of each service.
 *
 * What is checked: the services read afresh only where the page asks (configd's "!"), else configd's
 * reading of the last 5 s, and the ACL asked a service at a time, not a row at a time; a user who may
 * open every service's page sees the four cards and every session, each
 * named as its service's own page names it; a user who may open only some sees only theirs, and of the
 * others a card that says so and nothing else; Disconnect only on the portal's and OpenVPN's sessions,
 * and only for a user who may call that service's own disconnect; the filter by service; each field
 * checked for its form, a link only to the service's own page; an answer that cannot be read said on
 * the cards; a model that cannot be read leaving its sessions named by their keys; Disconnect only by
 * POST, only for a session in its service's form, through the plugin's own configd action, its answer
 * passed on in its form only - how an OpenVPN client was ended, how many OpenVPN ended, and why one was
 * refused among it.
 *
 *   php tools/test-mvc.php
 */

namespace OPNsense\Base {
    class Request
    {
        public $post = true;
        public $data = [];

        public function isPost()
        {
            return $this->post;
        }

        public function has($name)
        {
            return isset($this->data[$name]);
        }

        public function get($name, $filter = null, $default = null)
        {
            return $this->data[$name] ?? $default;
        }

        public function getPost($name = null, $filter = null, $default = null)
        {
            return $this->data[$name] ?? $default;
        }
    }

    class ApiControllerBase
    {
        public $request;
        public $user = 'root';

        public function __construct()
        {
            $this->request = new Request();
        }

        public function getUserName()
        {
            return $this->user;
        }

        protected function searchRecordsetBase($records, $fields = null, $defaultSort = null, $filter = null)
        {
            $rows = array_values(array_filter($records, function ($row) use ($filter) {
                return !is_callable($filter) || $filter($row);
            }));
            return ['total' => count($rows), 'rowCount' => count($rows), 'current' => 1, 'rows' => $rows,
                'fields' => $fields, 'sort' => $defaultSort];
        }
    }

    class IndexController
    {
        public $view;

        public function __construct()
        {
            $this->view = new class {
                public $picked = null;

                public function pick($name)
                {
                    $this->picked = $name;
                }
            };
        }
    }
}

namespace OPNsense\Core {
    class Backend
    {
        public static $answers = [];
        public static $asked = [];

        /* configd's preludes - "!" flushes the action's cached answer first - are no part of the action */
        public function configdRun($event, $detach = false)
        {
            self::$asked[] = [$event];
            return self::$answers[ltrim($event, '!& ')] ?? '';
        }

        public function configdpRun($event, $params = [], $detach = false)
        {
            self::$asked[] = [$event, $params];
            return self::$answers[ltrim($event, '!& ')] ?? '';
        }
    }

    class ACL
    {
        public static $patterns = [];
        public static $calls = 0;

        /* OPNsense 26.7's own (models/OPNsense/Core/ACL.php) */
        public function urlMatch($url, $urlmask)
        {
            $match = str_replace(array('.', '*', '?'), array('\.', '.*', '\?'), $urlmask);
            $match = preg_replace('@([/&?])\.\*$@', '($1.*)?', $match);
            $url = preg_replace('@#.*$@', '', $url);
            return (bool)preg_match("@^/{$match}$@", "{$url}");
        }

        public function isPageAccessible($username, $url)
        {
            self::$calls++;
            foreach (self::$patterns[$username] ?? [] as $mask) {
                if ($this->urlMatch($url, $mask)) {
                    return true;
                }
            }
            return false;
        }
    }

    /* config.xml as Config::object() gives it: here objects and lists in its shape, as a runner's PHP may
       have no SimpleXML */
    class Config
    {
        public static $object = null;

        public static function getInstance()
        {
            return new self();
        }

        public function object()
        {
            return self::$object;
        }
    }
}

namespace Stand {
    /* A model's list: what iterateItems() gives, by uuid */
    class Items
    {
        public $items = [];

        public function __construct($items)
        {
            $this->items = $items;
        }

        public function iterateItems()
        {
            foreach ($this->items as $uuid => $item) {
                yield $uuid => (object)$item;
            }
        }
    }

    class Models
    {
        public static $fail = [];
        public static $made = [];
    }
}

namespace OPNsense\CaptivePortal {
    class CaptivePortal
    {
        public $zones;

        public function __construct()
        {
            \Stand\Models::$made[] = 'portal';
            if (in_array('portal', \Stand\Models::$fail, true)) {
                throw new \Exception('no model');
            }
            $this->zones = (object)['zone' => new \Stand\Items([
                'z0' => ['zoneid' => '0', 'description' => 'Guests'],
                'z1' => ['zoneid' => '1', 'description' => 'Staff'],
            ])];
        }
    }
}

namespace OPNsense\OpenVPN {
    class OpenVPN
    {
        public $Instances;

        public function __construct()
        {
            \Stand\Models::$made[] = 'openvpn';
            if (in_array('openvpn', \Stand\Models::$fail, true)) {
                throw new \Exception('no model');
            }
            $this->Instances = (object)['Instance' => new \Stand\Items([
                'f4c2b6a0-3d1e-4c5b-9a8f-0e1d2c3b4a59' => ['role' => 'server', 'description' => 'Road warriors'],
                '7b9e2d14-6a3c-4f8e-b1d0-5c4b3a2f1e0d' => ['role' => 'client', 'description' => 'To the office'],
            ])];
        }
    }
}

namespace OPNsense\IPsec {
    class Swanctl
    {
        public $Connections;

        public function __construct()
        {
            \Stand\Models::$made[] = 'ipsec';
            if (in_array('ipsec', \Stand\Models::$fail, true)) {
                throw new \Exception('no model');
            }
            $this->Connections = (object)['Connection' => new \Stand\Items([
                '3c8f1a2b-9d4e-4f6a-8b7c-1d2e3f4a5b6c' => ['description' => 'Mobile users'],
            ])];
        }
    }
}

namespace OPNsense\Wireguard {
    class Client
    {
        public $clients;

        public function __construct()
        {
            \Stand\Models::$made[] = 'wireguard';
            if (in_array('wireguard', \Stand\Models::$fail, true)) {
                throw new \Exception('no model');
            }
            $this->clients = (object)['client' => new \Stand\Items([
                'c-heidi' => ['name' => 'heidi-phone', 'pubkey' => 'TbJDSpahVHZKmLOTwjMO9PXbZAEPsF4F9zt425UPO38='],
                'c-site' => ['name' => 'branch-office', 'pubkey' => 'iYbgyCb+9r25h9zjAAf7wkEY62vAa2XgSPOvZSESxpw='],
            ])];
        }
    }

    class Server
    {
        public $servers;

        public function __construct()
        {
            $this->servers = (object)['server' => new \Stand\Items([
                's0' => ['interface' => 'wg0', 'name' => 'phones', 'peers' => 'c-heidi'],
                /* the branch's key is a peer of wg1 only: on wg0 the same key would not be named */
                's1' => ['interface' => 'wg1', 'name' => 'branches', 'peers' => 'c-site,c-gone'],
            ])];
        }
    }
}

namespace {
    $root = dirname(__DIR__);
    require $root . '/src/opnsense/mvc/app/library/OPNsense/WhoIsOnline/Sessions.php';
    require $root . '/src/opnsense/mvc/app/library/OPNsense/WhoIsOnline/Names.php';
    require $root . '/src/opnsense/mvc/app/controllers/OPNsense/WhoIsOnline/Api/SessionsController.php';
    require $root . '/src/opnsense/mvc/app/controllers/OPNsense/WhoIsOnline/IndexController.php';

    use OPNsense\Core\ACL;
    use OPNsense\Core\Backend;
    use OPNsense\Core\Config;
    use OPNsense\WhoIsOnline\Api\SessionsController;
    use OPNsense\WhoIsOnline\Sessions;

    $failures = 0;
    $checks = 0;

    function check($name, $got, $want)
    {
        global $failures, $checks;
        $checks++;
        $ok = $got === $want;
        $failures += $ok ? 0 : 1;
        echo ($ok ? 'ok   ' : 'FAIL ') . $name . ($ok ? '' : ' - got ' . json_encode($got) . ', want ' . json_encode($want)) . "\n";
    }

    $answer = file_get_contents(__DIR__ . '/fixtures/sessions-answer.json');
    Backend::$answers['whoisonline list'] = $answer;
    /* the legacy sections OPNsense's own controllers read beside the models */
    Config::$object = (object)[
        'openvpn' => (object)['openvpn-server' => [(object)['vpnid' => '1', 'description' => 'Old server']]],
        'ipsec' => (object)['phase1' => [(object)['ikeid' => '1', 'descr' => 'Branch tunnel']]],
    ];

    /* the services' own privileges, as their ACL files at 26.7.9 have them, and the plugin's */
    $plugin = ['ui/whoisonline/*', 'api/whoisonline/*'];
    $portal = ['ui/captiveportal/*', 'api/captiveportal/*'];
    $openvpn = ['ui/openvpn/status', 'api/openvpn/service/*'];
    $ipsec = ['ui/ipsec/sessions', 'api/ipsec/sessions/*'];
    $wireguard = ['ui/wireguard/diagnostics/*', 'api/wireguard/service/*'];
    ACL::$patterns = [
        'root' => ['*'],
        'all' => array_merge($plugin, $portal, $openvpn, $ipsec, $wireguard),
        'ipsec' => array_merge($plugin, $ipsec),
        'none' => $plugin,
        'portal-page' => array_merge($plugin, ['ui/captiveportal/session']),
        'vpn' => array_merge($plugin, $openvpn, $wireguard),
    ];

    function search($user, $data = [])
    {
        $c = new SessionsController();
        $c->user = $user;
        $c->request->data = $data;
        Backend::$asked = [];
        \Stand\Models::$made = [];
        return $c->searchAction();
    }

    function by($rows, $field)
    {
        return array_map(function ($r) use ($field) {
            return $r[$field];
        }, $rows);
    }

    function row($rows, $service, $index = 0)
    {
        $found = array_values(array_filter($rows, function ($r) use ($service) {
            return $r['service'] === $service;
        }));
        return $found[$index] ?? null;
    }

    /* --- a user who may open every service's page ------------------------------------------------------- */

    $out = search('root', ['fresh' => '1']);
    check('the page opening, at Refresh, after a Disconnect (fresh=1): the services read afresh - configd\'s "!" '
        . 'before the action, which flushes its kept answer', [Backend::$asked, count($out['rows'])],
        [[['!whoisonline list']], 11]);
    search('root', ['fresh' => 'yes']);
    check('fresh as anything else: configd\'s reading of the last 5 s', Backend::$asked, [['whoisonline list']]);
    ACL::$calls = 0;
    search('all');
    $few = ACL::$calls;
    $many = json_decode($answer, true);
    for ($i = 0; $i < 200; $i++) {
        $many['sessions'][] = ['service' => 'portal', 'where' => '0', 'id' => sprintf('bWFueS1sb2dpbnMt%04d', $i),
            'user' => 'u' . $i, 'address' => '192.0.2.' . ($i % 250)];
    }
    Backend::$answers['whoisonline list'] = json_encode($many);
    ACL::$calls = 0;
    $out = search('all');
    check('the ACL asked a service at a time, not a row at a time: as many questions for 211 rows as for 11',
        [count($out['rows']), ACL::$calls, $few < 20], [211, $few, true]);
    Backend::$answers['whoisonline list'] = $answer;

    $out = search('root');
    check('one reading of the services for the grid and the cards', Backend::$asked, [['whoisonline list']]);
    check('the four cards, in the page\'s order, with their states and counts',
        array_map(function ($s) {
            return [$s['service'], $s['state'], $s['count']];
        }, $out['sources']),
        [['portal', 'running', 3], ['openvpn', 'running', 2], ['ipsec', 'running', 3], ['wireguard', 'running', 3]]);
    check('a card\'s details: the portal\'s zones, OpenVPN\'s servers and the one not answering',
        [$out['sources'][0]['zones'], $out['sources'][1]['servers'], $out['sources'][1]['failed'],
            $out['sources'][2]['connections'], $out['sources'][3]['instances'], $out['sources'][3]['peers']], [1, 1, 1, 3, 2, 5]);
    check('every session: eleven rows, by service, then user', [count($out['rows']), by($out['rows'], 'service')],
        [11, ['portal', 'portal', 'portal', 'openvpn', 'openvpn', 'ipsec', 'ipsec', 'ipsec', 'wireguard', 'wireguard', 'wireguard']]);
    check('the grid searched by user, address and where, sorted by the page\'s order', [$out['fields'], $out['sort']],
        [['user', 'address', 'where_name'], 'order']);
    check('os-xgs-npu and the time of the reading passed on', [$out['xgs'], $out['time']], [false, 1795012300]);
    $kept = Backend::$answers['whoisonline list'];
    $said = [$out['selfcheck']];
    foreach (['off', 'late', '<b>', 1] as $how) {
        Backend::$answers['whoisonline list'] = json_encode(['selfcheck' => $how] + json_decode($kept, true));
        $said[] = search('root')['selfcheck'];
    }
    Backend::$answers['whoisonline list'] = $kept;
    check('Disconnect switched off by the self-check, or its switch not done yet, passed on; nothing else is', $said,
        [null, 'off', 'late', null, null]);

    $alice = row($out['rows'], 'portal', 1);
    check('a portal login as a row: its zone\'s description, user, address, since, the portal\'s bytes, its page, Disconnect',
        $alice, ['key' => 'portal:0:fXoDd0Y3NqMmkrPkDAqguQ==', 'service' => 'portal', 'where' => '0', 'where_name' => 'Guests',
            'id' => 'fXoDd0Y3NqMmkrPkDAqguQ==', 'user' => 'alice', 'kind' => '', 'address' => '192.0.2.10',
            'since' => 1795011879, 'handshake' => null, 'bytes_in' => 14495162811, 'bytes_out' => 10861661,
            'link' => '/ui/captiveportal/session', 'can_disconnect' => true, 'order' => 1]);
    check('the zone\'s allowed address: no user, its kind, no Disconnect - it is the zone\'s setting',
        [row($out['rows'], 'portal', 0)['user'], row($out['rows'], 'portal', 0)['kind'], row($out['rows'], 'portal', 0)['can_disconnect']],
        ['', 'address', false]);
    $dave = row($out['rows'], 'openvpn', 0);
    check('an OpenVPN client: its instance\'s description, the page\'s search by its real address, Disconnect',
        [$dave['user'], $dave['where_name'], $dave['link'], $dave['can_disconnect']],
        ['dave', 'Road warriors', '/ui/openvpn/status#search=udp4%3A203.0.113.7%3A51234', true]);
    $ike = array_values(array_filter($out['rows'], function ($r) {
        return $r['service'] === 'ipsec';
    }));
    check('IPsec: by connection\'s description - a legacy phase 1 by the number in its name - no Disconnect',
        array_map(function ($r) {
            return [$r['user'], $r['where_name'], $r['link'], $r['can_disconnect']];
        }, $ike),
        [['203.0.113.80', 'Branch tunnel', '/ui/ipsec/sessions#search=con1', false],
            ['CN=grace', 'Mobile users', '/ui/ipsec/sessions#search=3c8f1a2b-9d4e-4f6a-8b7c-1d2e3f4a5b6c', false],
            ['frank', 'Mobile users', '/ui/ipsec/sessions#search=3c8f1a2b-9d4e-4f6a-8b7c-1d2e3f4a5b6c', false]]);
    $wg = array_values(array_filter($out['rows'], function ($r) {
        return $r['service'] === 'wireguard';
    }));
    check('WireGuard: each peer by the name its interface gives its key, else its key\'s first characters; the '
        . 'instance\'s name; its last handshake; no Disconnect',
        array_map(function ($r) {
            return [$r['user'], $r['where_name'], $r['since'], $r['handshake'] > 0, $r['link'], $r['can_disconnect']];
        }, $wg),
        [['branch-office', 'branches', null, true, '/ui/wireguard/diagnostics', false],
            ['gQfuMK1J…', 'phones', null, true, '/ui/wireguard/diagnostics', false],
            ['heidi-phone', 'phones', null, true, '/ui/wireguard/diagnostics', false]]);

    /* --- users who may open some of the services ------------------------------------------------------- */

    $out = search('ipsec');
    check('a user with IPsec\'s page alone: its sessions only', array_unique(by($out['rows'], 'service')), ['ipsec']);
    check('and of the other three, a card that says so and nothing else',
        [$out['sources'][0], $out['sources'][1], $out['sources'][3]],
        [['service' => 'portal', 'state' => 'hidden'], ['service' => 'openvpn', 'state' => 'hidden'],
            ['service' => 'wireguard', 'state' => 'hidden']]);
    check('IPsec\'s own card for it, as it is', [$out['sources'][2]['state'], $out['sources'][2]['count']], ['running', 3]);
    check('its names read, and no other service\'s model', [$out['rows'][0]['where_name'], \Stand\Models::$made],
        ['Branch tunnel', ['ipsec']]);
    $out = search('none');
    check('a user with the plugin\'s page alone: four hidden cards, no session',
        [by($out['sources'], 'state'), $out['rows']], [['hidden', 'hidden', 'hidden', 'hidden'], []]);
    $out = search('portal-page');
    check('a user who may open the portal\'s Sessions page but not call its disconnect: its sessions, no Disconnect',
        [array_unique(by($out['rows'], 'service')), array_unique(by($out['rows'], 'can_disconnect'))], [['portal'], [false]]);
    $out = search('vpn');
    check('a user with OpenVPN\'s and WireGuard\'s pages: theirs, OpenVPN\'s Disconnect',
        [array_values(array_unique(by($out['rows'], 'service'))), row($out['rows'], 'openvpn')['can_disconnect']],
        [['openvpn', 'wireguard'], true]);

    /* --- the filter, and answers that are not right ------------------------------------------------------ */

    $out = search('root', ['service' => ['ipsec', 'wireguard']]);
    check('the filter by service: those rows, all four cards', [array_values(array_unique(by($out['rows'], 'service'))), count($out['sources'])],
        [['ipsec', 'wireguard'], 4]);
    $out = search('root', ['service' => 'portal']);
    check('a filter that is no list: ignored', count($out['rows']), 11);

    Backend::$answers['whoisonline list'] = 'Execute error';
    $out = search('all');
    check('an answer that cannot be read: each card the service may see says so, no session',
        [array_map(function ($s) {
            return [$s['state'], $s['why'] ?? null];
        }, $out['sources']), $out['rows']], [array_fill(0, 4, ['error', 'no_answer']), []]);
    $out = search('ipsec');
    check('and to a user who may see IPsec alone, the other three hidden still', by($out['sources'], 'state'),
        ['hidden', 'hidden', 'error', 'hidden']);

    $bad = json_decode($answer, true);
    $bad['sources']['portal'] = ['state' => 'exploded', 'count' => 3];
    $bad['sources']['openvpn']['why'] = '<b>x</b>';
    $bad['sources']['openvpn']['text'] = "first\nsecond";
    $bad['sources']['ipsec']['connections'] = '3';
    $bad['sessions'][] = ['service' => 'telnet', 'where' => 'x', 'id' => '1', 'user' => 'mallory'];
    $bad['sessions'][] = ['service' => 'portal', 'where' => '0 or 1', 'id' => 'abc', 'user' => 'mallory'];
    $bad['sessions'][] = ['service' => 'portal', 'where' => '0', 'id' => '<script>', 'user' => 'mallory'];
    $bad['sessions'][] = ['service' => 'ipsec', 'where' => 'con1', 'id' => '5x', 'user' => 'mallory'];
    $bad['sessions'][] = ['service' => 'openvpn', 'where' => 'f4c2b6a0-3d1e-4c5b-9a8f-0e1d2c3b4a59', 'id' => '192.0.2.9:1',
        'user' => "eve\nroot", 'address' => '<img src=x>', 'since' => '12', 'bytes_in' => '9', 'bytes_out' => -4];
    $bad['sessions'][] = $bad['sessions'][3];
    Backend::$answers['whoisonline list'] = json_encode($bad);
    $out = search('root');
    check('a state that is not one: the card an error', [$out['sources'][0]['state'], $out['sources'][0]['why']], ['error', 'no_answer']);
    check('a why that is not one dropped; a text of two lines dropped; a count that is a string dropped',
        [isset($out['sources'][1]['why']), isset($out['sources'][1]['text']), isset($out['sources'][2]['connections'])],
        [false, false, false]);
    $eve = array_values(array_filter($out['rows'], function ($r) {
        return $r['id'] === '192.0.2.9:1';
    }));
    check('sessions not in their form left out - an unknown service, a where, a portal id, an IPsec id - and one twice once',
        count($out['rows']), 12);
    check('a user name of two lines left empty, an address that is markup left empty, numbers that are strings none',
        [$eve[0]['user'], $eve[0]['address'], $eve[0]['since'], $eve[0]['bytes_in'], $eve[0]['bytes_out']], ['', '', null, 0, 0]);

    /* the captive portal stopped, the clients it let in still passing */
    $stopped = json_decode($answer, true);
    $stopped['sources']['portal'] = ['state' => 'stopped', 'zones' => 1, 'count' => 2, 'seconds' => 0.1];
    Backend::$answers['whoisonline list'] = json_encode($stopped);
    $out = search('root');
    check('the captive portal stopped with clients still passing: a state of its own, its count; its logins with Disconnect',
        [$out['sources'][0], row($out['rows'], 'portal', 1)['can_disconnect']],
        [['service' => 'portal', 'state' => 'stopped', 'count' => 2, 'zones' => 1], true]);

    /* a zone's allowed subnet and allowed MAC address, which the portal keeps as sessions of their own */
    $allowed = json_decode($answer, true);
    $allowed['sessions'][] = ['service' => 'portal', 'where' => '0', 'id' => 'c3VibmV0LWVudHJ5LTAwMQ==', 'user' => '',
        'kind' => 'address', 'address' => '192.0.2.128/25'];
    $allowed['sessions'][] = ['service' => 'portal', 'where' => '0', 'id' => 'djYtc3VibmV0LWVudHJ5MQ==', 'user' => '',
        'kind' => 'address', 'address' => '2001:db8:20::/64'];
    $allowed['sessions'][] = ['service' => 'portal', 'where' => '0', 'id' => 'bWFjLWVudHJ5LTAwMDAwMQ==', 'user' => '',
        'kind' => 'mac', 'address' => ''];
    $allowed['sessions'][] = ['service' => 'portal', 'where' => '0', 'id' => 'YmFkLXByZWZpeC0wMDAwMQ==', 'user' => 'x',
        'address' => '192.0.2.0/129'];
    $allowed['sessions'][] = ['service' => 'openvpn', 'where' => 'f4c2b6a0-3d1e-4c5b-9a8f-0e1d2c3b4a59',
        'id' => 'udp4:192.0.2.77:1', 'user' => 'x', 'kind' => 'address'];
    Backend::$answers['whoisonline list'] = json_encode($allowed);
    $out = search('root');
    $byid = [];
    foreach ($out['rows'] as $r) {
        $byid[$r['id']] = $r;
    }
    check('an allowed subnet shown as written, IPv4 and IPv6; an allowed MAC address with no address yet; none of '
        . 'the zone\'s allowed entries with Disconnect, a login with it',
        [$byid['c3VibmV0LWVudHJ5LTAwMQ==']['address'], $byid['djYtc3VibmV0LWVudHJ5MQ==']['address'],
            $byid['bWFjLWVudHJ5LTAwMDAwMQ==']['kind'], $byid['c3VibmV0LWVudHJ5LTAwMQ==']['can_disconnect'],
            $byid['djYtc3VibmV0LWVudHJ5MQ==']['can_disconnect'], $byid['bWFjLWVudHJ5LTAwMDAwMQ==']['can_disconnect'],
            $byid['fXoDd0Y3NqMmkrPkDAqguQ==']['can_disconnect']],
        ['192.0.2.128/25', '2001:db8:20::/64', 'mac', false, false, false, true]);
    check('a prefix past 128 is no address; a kind only on a portal row',
        [$byid['YmFkLXByZWZpeC0wMDAwMQ==']['address'], $byid['udp4:192.0.2.77:1']['kind'],
            $byid['udp4:192.0.2.77:1']['can_disconnect']], ['', '', true]);
    Backend::$answers['whoisonline list'] = $answer;

    \Stand\Models::$fail = ['portal', 'wireguard'];
    $out = search('root');
    check('a model that cannot be read: its sessions named by their keys, the page drawn',
        [row($out['rows'], 'portal', 1)['where_name'], by(array_values(array_filter($out['rows'], function ($r) {
            return $r['service'] === 'wireguard';
        })), 'user'), row($out['rows'], 'openvpn')['where_name']],
        ['0', ['gQfuMK1J…', 'iYbgyCb+…', 'TbJDSpah…'], 'Road warriors']);
    \Stand\Models::$fail = [];

    /* --- Disconnect ------------------------------------------------------------------------------------- */

    function disconnect($user, $data, $post = true)
    {
        $c = new SessionsController();
        $c->user = $user;
        $c->request->data = $data;
        $c->request->post = $post;
        Backend::$asked = [];
        return $c->disconnectAction();
    }

    Backend::$answers['whoisonline disconnect'] = json_encode(['status' => 'disconnected', 'dropped' => 2, 'released' => 2,
        'left' => [], 'notes' => ['said']]);
    $out = disconnect('all', ['service' => 'portal', 'where' => '0', 'id' => 'fXoDd0Y3NqMmkrPkDAqguQ==']);
    check('a portal session: through the plugin\'s configd action, with its service, zone and id',
        [$out, Backend::$asked], [['status' => 'disconnected', 'dropped' => 2, 'released' => 2, 'left' => 0],
            [['whoisonline disconnect', ['portal', '0', 'fXoDd0Y3NqMmkrPkDAqguQ==']]]]);
    $out = disconnect('all', ['service' => 'openvpn', 'where' => 'f4c2b6a0-3d1e-4c5b-9a8f-0e1d2c3b4a59', 'id' => 'udp4:203.0.113.7:51234']);
    check('an OpenVPN client: the same', Backend::$asked,
        [['whoisonline disconnect', ['openvpn', 'f4c2b6a0-3d1e-4c5b-9a8f-0e1d2c3b4a59', 'udp4:203.0.113.7:51234']]]);
    $out = disconnect('all', ['service' => 'portal', 'where' => '0', 'id' => 'fXoDd0Y3NqMmkrPkDAqguQ=='], false);
    check('not a POST: failed, nothing asked', [$out, Backend::$asked], [['status' => 'failed'], []]);
    foreach ([
        ['portal-page', 'portal', '0', 'fXoDd0Y3NqMmkrPkDAqguQ==', 'a user who may open the portal\'s page but not call its disconnect'],
        ['ipsec', 'portal', '0', 'fXoDd0Y3NqMmkrPkDAqguQ==', 'a user without the portal\'s privilege'],
        ['root', 'ipsec', 'con1', '3', 'an IPsec session, whose own disconnect ends a whole connection'],
        ['root', 'wireguard', 'wg0', 'TbJDSpahVHZKmLOTwjMO9PXbZAEPsF4F9zt425UPO38=', 'a WireGuard peer'],
        ['root', 'portal', '0; reboot', 'fXoDd0Y3NqMmkrPkDAqguQ==', 'a zone that is no number'],
        ['root', 'portal', '0', "fXoD'd0", 'a session id with a quote'],
        ['root', 'portal', '0', "fXoDd0Y3NqMmkrPkDAqguQ==\n", 'a session id with a line break'],
        ['root', 'openvpn', 'f4c2b6a0 3d1e', 'udp4:203.0.113.7:51234', 'an instance with a space'],
        ['root', 'openvpn', 'f4c2b6a0-3d1e-4c5b-9a8f-0e1d2c3b4a59', 'udp4:203.0.113.7:51234 all', 'an address with a space'],
        ['root', 'telnet', '0', '1', 'a service that is none of these'],
    ] as [$user, $service, $where, $id, $what]) {
        $out = disconnect($user, ['service' => $service, 'where' => $where, 'id' => $id]);
        check('refused, nothing asked: ' . $what, [$out, Backend::$asked], [['status' => 'refused'], []]);
    }
    $out = disconnect('vpn', ['service' => 'openvpn', 'where' => 'f4c2b6a0-3d1e-4c5b-9a8f-0e1d2c3b4a59', 'id' => 'udp4:203.0.113.7:51234']);
    check('OpenVPN\'s Disconnect for a user with OpenVPN\'s privilege', count(Backend::$asked), 1);
    Backend::$answers['whoisonline disconnect'] = json_encode(['status' => 'exploded', 'dropped' => '<b>', 'left' => ['a', 'b']]);
    $out = disconnect('all', ['service' => 'portal', 'where' => '0', 'id' => 'fXoDd0Y3NqMmkrPkDAqguQ==']);
    check('an answer not in its form: failed, its numbers none, what is left counted', $out,
        ['status' => 'failed', 'dropped' => null, 'left' => 2]);
    Backend::$answers['whoisonline disconnect'] = '';
    $out = disconnect('all', ['service' => 'portal', 'where' => '0', 'id' => 'fXoDd0Y3NqMmkrPkDAqguQ==']);
    check('no answer: failed', $out, ['status' => 'failed']);
    Backend::$answers['whoisonline disconnect'] = json_encode(['status' => 'gone', 'dropped' => 'unknown', 'released' => 1]);
    $out = disconnect('all', ['service' => 'portal', 'where' => '0', 'id' => 'fXoDd0Y3NqMmkrPkDAqguQ==']);
    check('gone, with what is not known said as such', $out, ['status' => 'gone', 'dropped' => 'unknown', 'released' => 1, 'left' => 0]);
    $dave = ['service' => 'openvpn', 'where' => 'f4c2b6a0-3d1e-4c5b-9a8f-0e1d2c3b4a59', 'id' => 'udp4:203.0.113.7:51234'];
    Backend::$answers['whoisonline disconnect'] = json_encode(['status' => 'disconnected', 'by' => 'address', 'clients' => 1]);
    check('an OpenVPN client ended: how, and how many clients OpenVPN ended', disconnect('all', $dave),
        ['status' => 'disconnected', 'left' => 0, 'by' => 'address', 'clients' => 1]);
    Backend::$answers['whoisonline disconnect'] = json_encode(['status' => 'refused', 'why' => 'shared', 'clients' => 2]);
    check('a client OpenVPN finds only by a common name two clients share: refused, why and how many passed on',
        disconnect('all', $dave), ['status' => 'refused', 'left' => 0, 'clients' => 2, 'why' => 'shared']);
    Backend::$answers['whoisonline disconnect'] = json_encode(['status' => 'refused', 'why' => 'name']);
    check('one whose common name OpenVPN\'s kill cannot take: refused, why passed on', disconnect('all', $dave),
        ['status' => 'refused', 'left' => 0, 'why' => 'name']);
    Backend::$answers['whoisonline disconnect'] = json_encode(['status' => 'refused', 'why' => 'selfcheck']);
    check('refused while the self-check has Disconnect switched off: passed on, for the page to say so', disconnect('all', $dave),
        ['status' => 'refused', 'left' => 0, 'why' => 'selfcheck']);
    Backend::$answers['whoisonline disconnect'] = json_encode(['status' => 'failed', 'why' => 'shared', 'by' => '<b>',
        'clients' => '2']);
    check('why only with a refusal and only its words; how and how many only in their form', disconnect('all', $dave),
        ['status' => 'failed', 'left' => 0]);
    $unread = ['why' => 'the portal did not answer', 'cause' => 'unreadable', 'text' => 'Execute error'];
    $said = ['status' => 'failed', 'left' => 0];
    $failed = [
        [['status' => 'failed'] + $unread, $said + ['why' => 'unreadable', 'text' => 'Execute error'],
            'a service\'s answer unread - the cards\' word for it, and what came'],
        [['status' => 'failed', 'cause' => 'timeout'], $said + ['why' => 'timeout'], 'none in time'],
        [['status' => 'failed', 'cause' => 'timeout', 'text' => "two\nlines"], $said + ['why' => 'timeout'],
            'a text of two lines dropped'],
        [['status' => 'failed', 'cause' => '<b>', 'text' => 'x'], $said, 'a word that is not theirs'],
        [['status' => 'gone'] + $unread, ['status' => 'gone'] + $said, 'said of a failed one alone'],
    ];
    foreach ($failed as [$answer, $want, $what]) {
        Backend::$answers['whoisonline disconnect'] = json_encode($answer);
        check('why it failed: ' . $what, disconnect('all', $dave), $want);
    }
    Backend::$answers['whoisonline disconnect'] = json_encode(['status' => 'refused', 'why' => 'OpenVPN said <b>no</b>']);
    check('a why that is not one of the page\'s: not passed on', disconnect('all', $dave), ['status' => 'refused', 'left' => 0]);

    /* --- the page -------------------------------------------------------------------------------------- */

    $index = new \OPNsense\WhoIsOnline\IndexController();
    $index->indexAction();
    check('the page: its view', $index->view->picked, 'OPNsense/WhoIsOnline/index');
    check('the links are each service\'s own page: the ACL\'s patterns at 26.7.9 open them',
        array_map(function ($s) {
            return (new ACL())->isPageAccessible('all', Sessions::SERVICES[$s]['page']);
        }, array_keys(Sessions::SERVICES)), [true, true, true, true]);
    check('the services\' own disconnects, as their pages call them, under their privileges',
        [(new ACL())->isPageAccessible('all', Sessions::SERVICES['portal']['disconnect']),
            (new ACL())->isPageAccessible('all', Sessions::SERVICES['openvpn']['disconnect']),
            (new ACL())->isPageAccessible('portal-page', Sessions::SERVICES['portal']['disconnect'])], [true, true, false]);

    echo ($failures ? "$failures of $checks checks failed" : "$checks checks passed") . "\n";
    exit($failures ? 1 : 0);
}
