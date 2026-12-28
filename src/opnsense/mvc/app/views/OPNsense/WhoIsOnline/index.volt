{#
 # SPDX-License-Identifier: BSD-2-Clause
 # Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
 # Origin: os-whoisonline (https://github.com/AbdelmonemAwad/os-whoisonline). These lines bind every
 # copy of this file and every work made from it or from any part of it, whole or in excerpt: a
 # port, a translation into any human or programming language, a rewording, a restructuring or a
 # rewrite, and anything an automated system - a machine-learning model, a code or text generator -
 # produces with this file or any part of it as its input. Each such work keeps these lines and the
 # BSD-2-Clause licence text, as the licence's first condition requires. Removing, shortening or
 # rewording these lines, or presenting such a work without them, infringes the author's copyright.
 #
 # Reporting: Who Is Online (XGS: Who Is Online when os-xgs-npu is installed) - who is connected now
 # through the captive portal, OpenVPN, IPsec and WireGuard, in one grid, each service only for a user
 # who may open its own page; a Disconnect for a portal session and an OpenVPN client.
 #}

<style>
    /* KIT-CSS-BEGIN */
    .xgs-cards { display: flex; flex-wrap: wrap; gap: 12px; padding: 15px; }
    .xgs-cards.xgs-top { padding: 0 0 15px; }
    .xgs-card { flex: 1 1 200px; min-width: 190px; border: 1px solid rgba(128, 128, 128, 0.25);
                border-inline-start: 4px solid #9e9e9e; border-radius: 3px; padding: 10px 14px;
                background-color: rgba(128, 128, 128, 0.04); }
    .xgs-card.ok { border-inline-start-color: #5cb85c; }
    .xgs-card.warn { border-inline-start-color: #f0ad4e; }
    .xgs-card.bad { border-inline-start-color: #d9534f; }
    .xgs-card .k { font-size: 11px; text-transform: uppercase; letter-spacing: .04em; opacity: 0.6; }
    .xgs-card .v { font-size: 19px; font-weight: 600; line-height: 1.3; margin: 2px 0; }
    .xgs-card .s { font-size: 12px; opacity: 0.7; }
    .xgs-card .fa { opacity: 0.35; float: inline-end; font-size: 18px; margin-top: 2px; }
    .xgs-head { padding-top: 5px; padding-bottom: 5px; font-size: 16px; }
    /* KIT-CSS-END */
    /* A grid whose columns fill the width shows a one-pixel sideways bar when no vertical one takes
       the difference; wide screens never need to scroll it sideways. */
    @media (min-width: 768px) {
        #grid-sessions .tabulator-tableholder { overflow-x: hidden; }
    }
    .ui-note { padding: 0 15px 10px; }
    .ui-bar { padding: 10px 15px; }
    .ui-bar .pull-right > * { margin-inline-start: 6px; }
</style>

<script>
    $(document).ready(function () {
        /* KIT-JS-BEGIN */
        /* A string as OPNsense's API and Volt's lang._() hand it over - escaped - made plain for .text(). */
        function plain(value) {
            return $('<textarea/>').html(value === null || value === undefined ? '' : String(value)).text();
        }

        /* One card: cls '' (grey, no judgement), 'ok', 'warn' or 'bad'; icon a Font Awesome name. */
        function card(cls, icon, key, value, sub) {
            return $('<div class="xgs-card"/>').addClass(cls)
                .append($('<i class="fa"/>').addClass(icon))
                .append($('<div class="k"/>').text(plain(key)))
                .append($('<div class="v"/>').text(plain(value)))
                .append($('<div class="s"/>').text(plain(sub || ' ')));
        }

        /* Until the first reading: the same cards, their keys, and an ellipsis for every value. */
        function cards_wait(target, keys) {
            $(target).empty();
            $.each(keys, function (i, key) {
                $(target).append(card('', 'fa-ellipsis-h', key, '…', ''));
            });
        }

        /* The selected tab kept in the address, as on OPNsense's own tabbed pages. */
        function keep_tab() {
            if (window.location.hash !== '') {
                $('a[href="' + window.location.hash + '"]').tab('show');
            }
            $('.nav-tabs a').on('shown.bs.tab', function (e) {
                history.pushState(null, null, e.target.hash);
            });
        }
        /* KIT-JS-END */

        const switched_off = "{{ lang._('switched off by the self-check: something it relies on in OPNsense changed. It is switched on again when a later check passes: every hour, and at the next boot or update.') }}";

        /* a part the self-check has switched off (selfcheck.py), or whose switch is not done yet: said above the
           sessions; outcome() says it where a Disconnect is refused for it */
        function say_held(target, part, how) {
            $(target).text(!how ? '' : plain(part) + ': ' + plain(how === 'late' ?
                "{{ lang._('not yet switched off, or on again, by the self-check: something it relies on in OPNsense changed. It is tried every hour, and at the next boot or update; until then it may be as it was.') }}" :
                switched_off)).toggle(!!how);
        }

        const service_text = {
            'portal': "{{ lang._('Captive Portal') }}",
            'openvpn': "{{ lang._('OpenVPN') }}",
            'ipsec': "{{ lang._('IPsec') }}",
            'wireguard': "{{ lang._('WireGuard') }}"
        };
        const service_icon = {'portal': 'fa-paper-plane-o', 'openvpn': 'fa-lock', 'ipsec': 'fa-lock', 'wireguard': 'fa-lock'};
        /* why a service is not running, or could not be read, as the collector names it; a service's own
           sentence first, then the common one */
        const why_text = {
            'no_zone': "{{ lang._('No zone is on.') }}",
            'stopped': "{{ lang._('The service is stopped.') }}",
            'no_instance': "{{ lang._('No instance runs.') }}",
            'no_server': "{{ lang._('No server instance runs.') }}",
            'not_active': "{{ lang._('strongSwan is not running.') }}",
            'timeout': "{{ lang._('It did not answer in time.') }}",
            'no_configctl': "{{ lang._('configd could not be asked.') }}",
            'status': "{{ lang._('Its status could not be read.') }}",
            'unreadable': "{{ lang._('Its answer could not be read.') }}",
            'failed': "{{ lang._('It could not be read.') }}",
            'no_answer': "{{ lang._('The reading of the services failed.') }}",
            'openvpn:failed': "{{ lang._('No server instance answered.') }}",
            'wireguard:failed': "{{ lang._('WireGuard could not list its instances.') }}"
        };

        function count(n) {
            return n === null || n === undefined || n === '' ? '-' : Number(n).toLocaleString();
        }

        function when(ts) {
            return ts ? new Date(ts * 1000).toLocaleString() : '-';
        }

        /* bytes in decimal units, as OPNsense's own status pages print them */
        function bytes(n) {
            n = Number(n || 0);
            const units = ['B', 'KB', 'MB', 'GB', 'TB', 'PB'];
            let i = 0;
            while (n >= 1000 && i < units.length - 1) {
                n /= 1000;
                i++;
            }
            return (i === 0 ? String(n) : n.toLocaleString(undefined, {maximumFractionDigits: 1})) + ' ' + units[i];
        }

        /* A card's sub-line, as card() takes it: escaped, the way lang._() and the API hand text over. */
        function why(source) {
            const said = why_text[source.service + ':' + source.why] || why_text[source.why] || '';
            return [said, source.text || ''].filter(Boolean).join(' ');
        }

        /* what a running service has, under its count - OPNsense's own words for them where it has them */
        function detail(source) {
            switch (source.service) {
                case 'portal':
                    return "{{ lang._('Zones on: %s') }}".replace('%s', count(source.zones));
                case 'openvpn':
                    return "{{ lang._('Servers') }}" + ': ' + count(source.servers) +
                        (source.failed ? ' · ' + "{{ lang._('not answering: %s') }}".replace('%s', count(source.failed)) : '');
                case 'ipsec':
                    return "{{ lang._('Connections') }}" + ': ' + count(source.connections);
                case 'wireguard':
                    return "{{ lang._('Instances') }}" + ': ' + count(source.instances) + ' · ' +
                        "{{ lang._('Peers') }}" + ': ' + count(source.peers);
            }
            return '';
        }

        /* whether the last reading found the captive portal stopped: its Disconnect then lets nobody log in again */
        let portal_stopped = false;

        /*
         * Whether the grid's next request asks for the services read afresh. Each search, sort and page of
         * the grid is a request of its own, and configd keeps the reading 5 s for them (the action's
         * cache_ttl); the page reads afresh when it opens - the grid's first request - at Refresh, and
         * after a Disconnect.
         */
        let fresh = true;

        function read_again() {
            fresh = true;
            $('#wo-empty').hide();
            $('#grid-sessions').bootgrid('reload');
        }

        /*
         * Four cards, one for each service: how many are connected through it, or that it
         * is not running, could not be read, or is not shown to this user, who may not open its page - and
         * for the captive portal stopped with clients it let in still passing, amber: Services' stop ends
         * its web servers and its background process, not its rules.
         */
        function draw(data) {
            const $cards = $('#wo-cards').empty();
            say_held('#wo-held', "{{ lang._('Disconnect') }}", data && data.selfcheck);
            /* no answer the page can read: each service's card says so */
            const sources = data && Array.isArray(data.sources) ? data.sources :
                $.map(['portal', 'openvpn', 'ipsec', 'wireguard'], function (service) {
                    return {service: service, state: 'error', why: 'no_answer'};
                });
            let hidden = 0;
            portal_stopped = false;
            $.each(sources, function (i, source) {
                const key = service_text[source.service] || source.service;
                const icon = service_icon[source.service] || 'fa-users';
                if (source.state === 'running') {
                    $cards.append(card('ok', icon, key, count(source.count), detail(source)));
                } else if (source.state === 'stopped') {
                    portal_stopped = portal_stopped || source.service === 'portal';
                    $cards.append(card('warn', icon, key, count(source.count),
                        "{{ lang._('Stopped: the clients it let in still pass, nobody new can log in, and no timeout ends them.') }}"));
                } else if (source.state === 'not_running') {
                    $cards.append(card('', icon, key, "{{ lang._('not running') }}", why(source)));
                } else if (source.state === 'hidden') {
                    hidden++;
                    $cards.append(card('', icon, key, '-', "{{ lang._('Not shown: you may not open its page.') }}"));
                } else {
                    $cards.append(card('bad', icon, key, "{{ lang._('error') }}", why(source)));
                }
            });
            $('#wo-none').toggle(sources.length > 0 && hidden === sources.length);
            $('#wo-xgs').toggle(!!(data && data.xgs));
            $('#wo-alone').toggle(!!data && !data.xgs);
        }

        /*
         * What the page says of a Disconnect's answer: [the alert's type, its text], or null where the
         * session ended as asked and nothing more is to be said. OpenVPN finds a client by its common name
         * only where its real address has no form OpenVPN's kill takes (an IPv6 one, say), and ends every
         * client with that name: the plugin then refuses a name other clients share, and one the kill
         * cannot take. A service whose answer could not be read is named, with why, in its card's words.
         */
        function outcome(data, service) {
            if (data && data.status === 'refused' && data.why === 'shared') {
                return [BootstrapDialog.TYPE_DANGER, "{{ lang._('Not disconnected: OpenVPN finds this client only by its certificate\'s common name, which %s clients of the instance share, and its kill would end them all.') }}".replace('%s', count(data.clients))];
            }
            if (data && data.status === 'refused' && data.why === 'name') {
                return [BootstrapDialog.TYPE_DANGER, "{{ lang._('Not disconnected: OpenVPN finds this client only by its certificate\'s common name, which its kill cannot take - a name with a colon, or longer than 127 bytes.') }}"];
            }
            if (data && data.status === 'refused' && data.why === 'selfcheck') {
                return [BootstrapDialog.TYPE_WARNING, "{{ lang._('Disconnect') }}" + ': ' + switched_off];
            }
            if (data && data.status === 'disconnected' && data.clients > 1) {
                return [BootstrapDialog.TYPE_WARNING, "{{ lang._('Disconnected by its certificate\'s common name: OpenVPN ended %s clients of the instance that had it.') }}".replace('%s', count(data.clients))];
            }
            /* a portal session's address that its zone's table still held after the wait - one it roamed to,
               while the portal's background process does not run */
            if (data && data.status === 'disconnected' && data.left > 0) {
                return [BootstrapDialog.TYPE_WARNING, "{{ lang._('Disconnected, but the zone still lets %s of its addresses through, until the captive portal\'s background process takes them out: at its next round, or when the portal starts again.') }}".replace('%s', count(data.left))];
            }
            if (data && (data.status === 'disconnected' || data.status === 'gone')) {
                return null;
            }
            const unread = data && data.status === 'failed' && data.why ?
                why({service: service, why: data.why, text: data.text}) : '';
            return [BootstrapDialog.TYPE_DANGER, "{{ lang._('It could not be disconnected.') }}" + (unread ?
                ' ' + service_text[service] + ': ' + $('<span/>').text(plain(unread)).html() : '')];
        }

        /* The In and Out columns' help (each count's kind in the column's help): the note
           under the grid, as a tooltip on their headers. */
        function count_kind(column) {
            return $('<span/>').attr('title', plain("{{ lang._('In is what came from the user or peer, and Out what went to it, each as its service counts it: the captive portal the client\'s IP traffic, with what the coprocessor carried where os-xgs-npu\'s portal overlay runs; OpenVPN its encrypted link; IPsec the session\'s security associations; WireGuard the peer\'s transfer.') }}"))
                .text(plain(column.title)).prop('outerHTML');
        }

        /* An HTTP error on the grid's request - a session expired, a refusal, a timeout, a page that is not
           JSON - never reaches responseHandler (the wrapper's request rejects): the cards say so all the
           same, rather than keep their ellipses. */
        $(document).ajaxError(function (event, xhr, settings) {
            if (settings && typeof settings.url === 'string' && settings.url.indexOf('/api/whoisonline/sessions/search') === 0) {
                draw(null);
                $('#wo-empty').hide();
            }
        });

        /*
         * The line under an empty grid: why nobody is listed. Not after a search or a filter by service,
         * which may find nothing where others are connected; not where the answer is no list of rows; not
         * where a service could not be read, whose card says so and whose sessions are not known; and not
         * where every service is hidden from this user, which the warning above says already.
         */
        let narrowed = false;

        function empty_line(response) {
            const rows = response && Array.isArray(response.rows) ? response.rows : null;
            const shown = (response && Array.isArray(response.sources) ? response.sources : []).filter(function (source) {
                return source.state !== 'hidden';
            });
            const unread = shown.some(function (source) {
                return source.state === 'error';
            });
            const idle = shown.length > 0 && shown.filter(function (source) {
                return source.state === 'running' || source.state === 'stopped';
            }).length === 0;
            $('#wo-empty').text(plain(idle ?
                "{{ lang._('None of these services runs now, so nobody is connected through them: each card says why.') }}" :
                "{{ lang._('Nobody is connected now through these services.') }}"))
                .toggle(!narrowed && rows !== null && !rows.length && shown.length > 0 && !unread);
        }

        function user(row) {
            if (row.user) {
                return $('<span/>').text(plain(row.user)).html();
            }
            if (row.kind === 'address' || row.kind === 'mac') {
                const said = row.kind === 'address' ? "{{ lang._('allowed address') }}" : "{{ lang._('allowed MAC address') }}";
                return '<span class="text-muted">' + $('<span/>').text(plain(said)).html() + '</span>';
            }
            return '-';
        }

        /* The rows are built by the API controller, each field checked for its form there; what is text
           goes through .text() here all the same. */
        $('#grid-sessions').UIBootgrid({
            search: '/api/whoisonline/sessions/search',
            commands: {
                disconnect: {
                    method: function (event, cell) {
                        const row = cell.getData();
                        BootstrapDialog.confirm({
                            title: "{{ lang._('Disconnect this session') }}",
                            message: row.service === 'portal' && portal_stopped ?
                                "{{ lang._('The session ends now, by the captive portal\'s own action. The captive portal is stopped: nobody can log in again until it starts.') }}" :
                                "{{ lang._('The session ends now, by its service\'s own action. The user can log in or connect again.') }}",
                            type: BootstrapDialog.TYPE_WARNING,
                            btnOKLabel: "{{ lang._('Disconnect') }}",
                            callback: function (yes) {
                                if (!yes) {
                                    return;
                                }
                                /* a portal session's waits for the portal to let its addresses go: a few
                                   seconds, the spinner beside Refresh says it is under way */
                                $('#wo-progress').addClass('fa fa-spinner fa-pulse');
                                ajaxCall('/api/whoisonline/sessions/disconnect',
                                    {'service': row.service, 'where': plain(row.where), 'id': plain(row.id)}, function (data) {
                                        $('#wo-progress').removeClass('fa fa-spinner fa-pulse');
                                        const said = outcome(data, row.service);
                                        if (said) {
                                            BootstrapDialog.alert({
                                                type: said[0],
                                                title: "{{ lang._('Disconnect') }}",
                                                message: said[1]
                                            });
                                        }
                                        read_again();
                                    });
                            }
                        });
                    },
                    classname: 'fa fa-fw fa-times',
                    title: "{{ lang._('Disconnect') }}",
                    sequence: 10,
                    filter: function (cell) {
                        return !!cell.getData().can_disconnect;
                    }
                }
            },
            options: {
                selection: false,
                requestHandler: function (request) {
                    const wanted = $('#service_filter').val();
                    if (wanted && wanted.length > 0) {
                        request['service'] = wanted;
                    }
                    narrowed = !!(request && request.searchPhrase) || !!(wanted && wanted.length > 0);
                    /* the services read afresh; else configd's reading of the last 5 s */
                    if (fresh) {
                        request['fresh'] = 1;
                        fresh = false;
                    }
                    return request;
                },
                responseHandler: function (response) {
                    draw(response);
                    empty_line(response);
                    return response;
                },
                headerFormatters: {
                    bytes_in: count_kind,
                    bytes_out: count_kind
                },
                formatters: {
                    service: function (column, row) {
                        return $('<span/>').text(plain(service_text[row.service] || row.service)).html();
                    },
                    text: function (column, row) {
                        const value = row[column.id];
                        return value ? $('<span/>').text(plain(value)).html() : '-';
                    },
                    user: function (column, row) {
                        return user(row);
                    },
                    since: function (column, row) {
                        if (row.since) {
                            return $('<span/>').text(when(row.since)).html();
                        }
                        if (row.handshake) {
                            return '<span class="text-muted">' + $('<span/>').text(
                                plain("{{ lang._('last handshake %s') }}").replace('%s', when(row.handshake))).html() + '</span>';
                        }
                        return '-';
                    },
                    bytes: function (column, row) {
                        return $('<span/>').text(bytes(row[column.id])).html();
                    },
                    page: function (column, row) {
                        if (!row.link) {
                            return '-';
                        }
                        return $('<a/>').attr('href', plain(row.link)).append($('<i class="fa fa-fw fa-external-link"/>'))
                            .append($('<span/>').text(' ' + plain("{{ lang._('Open') }}"))).prop('outerHTML');
                    }
                }
            }
        });

        $('#service_filter').change(function () {
            $('#grid-sessions').bootgrid('reload');
        });
        $('#service_filter_container').detach().insertAfter('#grid-sessions-header .search');

        /* Refresh, the page's and the grid's own alike, and the reading after a Disconnect: afresh */
        $('#refreshAct').click(read_again);
        $('#grid-sessions-refresh-button').off('click').on('click', read_again);

        cards_wait('#wo-cards', [service_text.portal, service_text.openvpn, service_text.ipsec, service_text.wireguard]);
    });
</script>

<div class="xgs-cards xgs-top" id="wo-cards"></div>
<div id="wo-held" class="alert alert-warning" role="alert" style="display: none; margin: 0 0 10px;"></div>
<div id="wo-none" class="text-warning" style="display: none; padding: 0 0 10px;">{{ lang._('You may not open the page of any of these services, so none of their sessions is shown.') }}</div>

<div class="hidden">
    <div id="service_filter_container" class="btn-group">
        <select id="service_filter" data-title="{{ lang._('Service') }}" class="selectpicker" multiple="multiple" data-width="200px">
            <option value="portal">{{ lang._('Captive Portal') }}</option>
            <option value="openvpn">{{ lang._('OpenVPN') }}</option>
            <option value="ipsec">{{ lang._('IPsec') }}</option>
            <option value="wireguard">{{ lang._('WireGuard') }}</option>
        </select>
    </div>
</div>

<div class="content-box">
    <div class="ui-bar clearfix">
        <span class="pull-right">
            <i id="wo-progress"></i>
            <button id="refreshAct" class="btn btn-default btn-xs" type="button" title="{{ lang._('Refresh') }}"><i class="fa fa-fw fa-refresh"></i></button>
            <span><i class="fa fa-info-circle fa-sm fa-fw text-primary"></i> <small>{{ lang._('full help') }}</small> <a href="#"><i class="fa fa-toggle-off fa-fw text-danger" id="show_all_help_sessions"></i></a></span>
        </span>
        <span class="text-muted">{{ lang._('Who is connected now, through each service.') }}</span>
    </div>
    <div class="hidden text-muted ui-note" data-for="help_for_sessions">
        {{ lang._('Read from each service as its own page reads it, when this page opens, at Refresh and after a Disconnect; a search, a sort or another page within 5 s of a reading uses it. No history is kept.') }}
    </div>
    <div id="wo-xgs" style="display: none;"><div class="hidden text-muted ui-note" data-for="help_for_sessions">{{ lang._('os-xgs-npu is installed: Disconnect drops a portal session\'s connections on the coprocessor first where XGS: Settings has Cut in hardware on; once the portal has let the session go, every connection of its addresses is handed back to the host, where pf turns it away.') }}</div></div>
    <div id="wo-alone" style="display: none;"><div class="hidden text-muted ui-note" data-for="help_for_sessions">{{ lang._('Without os-xgs-npu, Disconnect is the portal\'s and OpenVPN\'s own.') }}</div></div>
    <table id="grid-sessions" class="table table-condensed table-hover table-striped table-responsive">
        <thead>
            <tr>
                <th data-column-id="key" data-type="string" data-identifier="true" data-visible="false">{{ lang._('ID') }}</th>
                <th data-column-id="service" data-formatter="service" data-type="string" data-width="9em">{{ lang._('Service') }}</th>
                <th data-column-id="where_name" data-formatter="text" data-type="string">{{ lang._('Through') }}</th>
                <th data-column-id="user" data-formatter="user" data-type="string">{{ lang._('User') }}</th>
                <th data-column-id="address" data-formatter="text" data-type="string">{{ lang._('Address') }}</th>
                <th data-column-id="since" data-formatter="since" data-type="numeric">{{ lang._('Since') }}</th>
                <th data-column-id="bytes_in" data-formatter="bytes" data-type="numeric" data-width="7em" data-visible="false">{{ lang._('In') }}</th>
                <th data-column-id="bytes_out" data-formatter="bytes" data-type="numeric" data-width="7em" data-visible="false">{{ lang._('Out') }}</th>
                <th data-column-id="link" data-formatter="page" data-sortable="false" data-width="6em" data-visible="false">{{ lang._('Page') }}</th>
                <th data-column-id="commands" data-formatter="commands" data-sortable="false" data-width="5em">{{ lang._('Commands') }}</th>
            </tr>
        </thead>
        <tbody></tbody>
        <tfoot></tfoot>
    </table>
    <div id="wo-empty" class="text-muted ui-note" style="display: none;"></div>
    <div class="hidden text-muted ui-note" data-for="help_for_sessions">
        {{ lang._('In is what came from the user or peer, and Out what went to it, each as its service counts it: the captive portal the client\'s IP traffic, with what the coprocessor carried where os-xgs-npu\'s portal overlay runs; OpenVPN its encrypted link; IPsec the session\'s security associations; WireGuard the peer\'s transfer.') }}
        {{ lang._('An IPsec row is one session, so the users of a road warrior connection are a row each. A WireGuard peer is listed while its last handshake is at most five minutes old, and WireGuard keeps no start time.') }}
        {{ lang._('Disconnect is there for a captive portal login and an OpenVPN client, through their own actions. A zone\'s allowed address or MAC address has none: it is the zone\'s setting, changed in Services: Captive Portal: Administration, and the portal would keep it out until it starts again. IPsec\'s own disconnect ends a whole connection, and WireGuard has none. Each service is shown only to a user who may open its own page.') }}
    </div>
</div>

{{ partial("OPNsense/WhoIsOnline/credit") }}
