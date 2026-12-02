<?php

/*
 * SPDX-License-Identifier: BSD-2-Clause
 * Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
 * Origin: os-whoisonline (https://github.com/AbdelmonemAwad/os-whoisonline). Any copy, port,
 * translation or rewrite of this file, by any person or tool, must keep these lines and the
 * BSD-2-Clause licence text; removing them infringes the author's copyright.
 */

namespace OPNsense\WhoIsOnline\Api;

use OPNsense\Base\ApiControllerBase;
use OPNsense\Core\ACL;
use OPNsense\Core\Backend;
use OPNsense\WhoIsOnline\Names;
use OPNsense\WhoIsOnline\Sessions;

/**
 * The page's grid and cards, and its Disconnect. The services are read as root through configd (the
 * collector, scripts/whoisonline/sessions.py); this controller gives the user only what the services'
 * own privileges let them see, adds the names from OPNsense's models, and keeps nothing.
 */
class SessionsController extends ApiControllerBase
{
    /**
     * OPNsense's own test of whether the user asking may open a page or call an API
     */
    private function mayOpen()
    {
        $acl = new ACL();
        $user = $this->getUserName();
        return function ($url) use ($acl, $user) {
            return $acl->isPageAccessible($user, $url);
        };
    }

    /**
     * The grid: the sessions the user may see, filtered by service, searched and sorted as OPNsense's
     * grids are; and, from the same reading, the four cards (sources), whether os-xgs-npu is installed
     * and when it was read. One reading of the services for the grid and the cards alike: configd keeps
     * the action's answer 5 s (cache_ttl), which the grid's search, sort and paging use; the page asks
     * for a fresh one (fresh=1) when it opens, at Refresh and after a Disconnect, which configd's "!"
     * before the action gives, as OPNsense's own filter rule statistics are read afresh.
     */
    public function searchAction()
    {
        $mayOpen = $this->mayOpen();
        $fresh = $this->request->has('fresh') && (string)$this->request->get('fresh') === '1';
        $answer = json_decode((string)(new Backend())->configdRun(($fresh ? '!' : '') . 'whoisonline list'), true);
        $view = Sessions::view(is_array($answer) ? $answer : null, $mayOpen, Names::read(Sessions::visible($mayOpen)));
        $wanted = $this->request->has('service') ? $this->request->get('service') : null;
        $filter = null;
        if (is_array($wanted) && !empty($wanted)) {
            $wanted = array_map('strval', $wanted);
            $filter = function ($row) use ($wanted) {
                return in_array($row['service'], $wanted, true);
            };
        }
        $result = $this->searchRecordsetBase($view['rows'], ['user', 'address', 'where_name'], 'order', $filter);
        $result['sources'] = $view['sources'];
        $result['xgs'] = $view['xgs'];
        $result['time'] = $view['time'];
        return $result;
    }

    /**
     * Disconnect: one captive portal session or OpenVPN client, through its service's own action, for a
     * user who may call that service's own disconnect - POST only
     */
    public function disconnectAction()
    {
        if (!$this->request->isPost()) {
            return ['status' => 'failed'];
        }
        $service = (string)$this->request->getPost('service', null, '');
        $where = (string)$this->request->getPost('where', null, '');
        $id = (string)$this->request->getPost('id', null, '');
        if (!Sessions::mayDisconnect($service, $this->mayOpen()) || !Sessions::target($service, $where, $id)) {
            return ['status' => 'refused'];
        }
        $answer = json_decode((string)(new Backend())->configdpRun('whoisonline disconnect', [$service, $where, $id]), true);
        return Sessions::disconnected($answer);
    }
}
