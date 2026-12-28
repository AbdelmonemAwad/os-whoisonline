#!/usr/bin/env node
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
 * The page's script (views/OPNsense/WhoIsOnline/index.volt), run under node: taken out of the template as
 * OPNsense would compile it in English - each lang._('...') the English it stands for - and run against a
 * small stand-in of jQuery that builds elements and writes them out as HTML, with stand-ins for OPNsense's
 * own page functions (ajaxCall, UIBootgrid, BootstrapDialog).
 *
 * What is checked: the four cards before a reading, from the grid's own answer (one reading for both),
 * for a service running, not running, in error with what it said, and not shown to the user; the lines
 * about os-xgs-npu and about a user who may open none of the services' pages; the filter by service in
 * the grid's request; the formatters - each value written as text, markup in one shown and never run, an
 * allowed address, WireGuard's last handshake for its start, the bytes, the link to the service's own
 * page; Disconnect offered only where the API says it may be, asked first, then sent with the session's
 * service, zone or instance and id as they are, said when it fails, and the grid read again; Refresh.
 *
 *   node tools/test-page.js
 */
'use strict';
const fs = require('fs');
const path = require('path');

const ROOT = path.dirname(__dirname);
const VOLT = path.join(ROOT, 'src/opnsense/mvc/app/views/OPNsense/WhoIsOnline/index.volt');

let failed = 0;
let checks = 0;

function check(name, got, want) {
    checks++;
    const ok = JSON.stringify(got) === JSON.stringify(want);
    if (!ok) {
        failed++;
        console.log('FAIL ' + name + ' - got ' + JSON.stringify(got) + ', want ' + JSON.stringify(want));
    } else {
        console.log('ok   ' + name);
    }
}

/* --- the script, as the template compiles it in English --------------------------------------------- */

const volt = fs.readFileSync(VOLT, 'utf8');
let script = volt.split('<script>')[1].split('</script>')[0].replace(/\{#[\s\S]*?#\}/g, '');
const BS = String.fromCharCode(92);
/* Volt escapes what lang._() gives as HTML: an apostrophe comes out as &#039; - so does this */
script = script.replace(/\{\{\s*lang\._\('((?:[^'\\]|\\.)*)'\)\s*\}\}/g, function (all, text) {
    return text.split(BS + "'").join('&#039;').split('"').join('&quot;');
});
check('the script: no Volt left in it once compiled', script.indexOf('{{'), -1);

/* --- a small jQuery ---------------------------------------------------------------------------------- */

function escape(text) {
    return String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function unescape(text) {
    return String(text).replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#039;/g, "'")
        .replace(/&amp;/g, '&');
}

class Node {
    constructor(tag, classes) {
        this.tag = tag;
        this.attrs = {};
        this.classes = classes ? classes.split(/\s+/).filter(Boolean) : [];
        this.children = [];
        this.raw = null;
        this.shown = true;
        this.props = {};
        this.handlers = {};
    }

    get text() {
        if (this.raw !== null) {
            /* a textarea's content is text, markup and all, as a browser parses it */
            return unescape(this.tag === 'textarea' ? this.raw : this.raw.split(/<[^>]*>/).join(''));
        }
        return this.children.map(c => (typeof c === 'string' ? c : c.text)).join('');
    }

    get inner() {
        if (this.raw !== null) {
            return this.raw;
        }
        return this.children.map(c => (typeof c === 'string' ? escape(c) : c.outer)).join('');
    }

    get outer() {
        let attrs = '';
        if (this.classes.length) {
            attrs += ' class="' + escape(this.classes.join(' ')) + '"';
        }
        for (const [k, v] of Object.entries(this.attrs)) {
            attrs += ' ' + k + '="' + escape(v) + '"';
        }
        return '<' + this.tag + attrs + '>' + this.inner + '</' + this.tag + '>';
    }
}

const byId = {};

function element(id) {
    return (byId[id] = byId[id] || Object.assign(new Node('div'), {id: id}));
}

function wrap(nodes) {
    const w = {
        nodes: nodes,
        addClass(c) {
            nodes.forEach(n => String(c).split(/\s+/).filter(Boolean).forEach(x => n.classes.includes(x) || n.classes.push(x)));
            return w;
        },
        removeClass(c) {
            nodes.forEach(n => (n.classes = n.classes.filter(x => !String(c).split(/\s+/).includes(x))));
            return w;
        },
        append(child) {
            nodes.forEach(n => {
                n.raw = null;
                (child && child.nodes ? child.nodes : [child]).forEach(c => n.children.push(c));
            });
            return w;
        },
        empty() {
            nodes.forEach(n => {
                n.children = [];
                n.raw = null;
            });
            return w;
        },
        text(value) {
            if (value === undefined) {
                return nodes.map(n => n.text).join('');
            }
            nodes.forEach(n => {
                n.raw = null;
                n.children = [String(value)];
            });
            return w;
        },
        html(value) {
            if (value === undefined) {
                return nodes.length ? nodes[0].inner : '';
            }
            nodes.forEach(n => {
                n.children = [];
                n.raw = String(value);
            });
            return w;
        },
        attr(name, value) {
            if (value === undefined) {
                return nodes.length ? nodes[0].attrs[name] : undefined;
            }
            nodes.forEach(n => (n.attrs[name] = String(value)));
            return w;
        },
        prop(name, value) {
            if (name === 'outerHTML') {
                return nodes.length ? nodes[0].outer : '';
            }
            if (value === undefined) {
                return nodes.length ? nodes[0].props[name] : undefined;
            }
            nodes.forEach(n => (n.props[name] = value));
            return w;
        },
        val(value) {
            if (value === undefined) {
                return nodes.length ? nodes[0].props.value : undefined;
            }
            nodes.forEach(n => (n.props.value = value));
            return w;
        },
        toggle(on) {
            nodes.forEach(n => (n.shown = !!on));
            return w;
        },
        show() {
            return w.toggle(true);
        },
        hide() {
            return w.toggle(false);
        },
        click(fn) {
            nodes.forEach(n => (n.handlers.click = fn));
            return w;
        },
        change(fn) {
            nodes.forEach(n => (n.handlers.change = fn));
            return w;
        },
        on(event, fn) {
            nodes.forEach(n => (n.handlers[event] = fn));
            return w;
        },
        off(event) {
            nodes.forEach(n => delete n.handlers[event]);
            return w;
        },
        detach() {
            nodes.forEach(n => (n.detached = true));
            return w;
        },
        insertAfter(target) {
            nodes.forEach(n => (n.after = target));
            return w;
        },
        tab() {
            return w;
        },
        UIBootgrid(options) {
            nodes.forEach(n => {
                n.grid = options;
                /* the wrapper's own Refresh in the grid's header (opnsense_bootgrid.js, _renderActionBar()):
                   the grid read again, its request as the requestHandler makes it */
                element(n.id + '-refresh-button').handlers.click = () => (n.reloads = (n.reloads || 0) + 1);
            });
            return w;
        },
        bootgrid(what) {
            nodes.forEach(n => (n.reloads = (n.reloads || 0) + (what === 'reload' ? 1 : 0)));
            return w;
        }
    };
    return w;
}

let ready = null;
let ajaxError = null;      /* jQuery's global handler of a failed request, as $(document).ajaxError() sets it */

function $(what) {
    if (typeof what === 'function') {
        ready = what;
        return;
    }
    if (what && what.nodes) {
        return what;
    }
    if (what === document) {
        return {ready: fn => (ready = fn), ajaxError: fn => (ajaxError = fn)};
    }
    const made = /^<(\w+)(?:\s+class="([^"]*)")?\s*\/?>$/.exec(String(what));
    if (made) {
        return wrap([new Node(made[1], made[2])]);
    }
    if (/^#[\w-]+$/.test(String(what))) {
        return wrap([element(String(what).slice(1))]);
    }
    return wrap([]);
}
$.map = function (list, fn) {
    return list.map((v, i) => fn(v, i));
};
$.each = function (list, fn) {
    if (Array.isArray(list)) {
        list.forEach((v, i) => fn(i, v));
    } else {
        Object.keys(list || {}).forEach(k => fn(k, list[k]));
    }
};

const asked = [];
const answers = {};
const dialogs = [];
const alerts = [];
const document = {};
const window = {location: {hash: ''}};
const history = {pushState() {}};
const BootstrapDialog = {
    TYPE_WARNING: 'warning',
    TYPE_DANGER: 'danger',
    confirm(options) {
        dialogs.push(options);
    },
    alert(options) {
        alerts.push(options);
    }
};

let ajaxCall = function (url, data, callback) {
    asked.push(['POST', url, data]);
    callback(answers[url]);
};

/* --- the page, run ----------------------------------------------------------------------------------- */

new Function('$', 'document', 'window', 'history', 'BootstrapDialog', 'ajaxCall', script)(
    $, document, window, history, BootstrapDialog, (url, data, callback) => ajaxCall(url, data, callback));
check('the script waits for the document', typeof ready, 'function');
ready();

function cards() {
    return element('wo-cards').children.map(c => ({
        cls: c.classes.filter(x => x !== 'xgs-card').join(' '),
        key: c.children[1].text,
        value: c.children[2].text,
        sub: c.children[3].text
    }));
}

check('before the first reading: the four cards, an ellipsis each', cards().map(c => [c.key, c.value]),
    [['Captive Portal', '…'], ['OpenVPN', '…'], ['IPsec', '…'], ['WireGuard', '…']]);
const grid = element('grid-sessions').grid;
check('the grid: its search, no selection', [grid.search, grid.options.selection], ['/api/whoisonline/sessions/search', false]);
check('the filter by service: put in the grid\'s header', [element('service_filter_container').detached,
    element('service_filter_container').after], [true, '#grid-sessions-header .search']);

/* the cards come from the grid's own answer: one reading of the services for both */
const n = x => Number(x).toLocaleString();
const running = {
    total: 11, rowCount: 11, current: 1, rows: [], xgs: false, time: 1795012300,
    sources: [
        {service: 'portal', state: 'running', count: 3, zones: 1},
        {service: 'openvpn', state: 'running', count: 2, servers: 1, failed: 1},
        {service: 'ipsec', state: 'running', count: 3, connections: 3},
        {service: 'wireguard', state: 'running', count: 3, instances: 2, peers: 5}
    ]
};
const passed = grid.options.responseHandler(running);
check('the answer handed on to the grid as it came', passed === running, true);
check('four services running: green, the count, what each has', cards(), [
    {cls: 'ok', key: 'Captive Portal', value: n(3), sub: 'Zones on: ' + n(1)},
    {cls: 'ok', key: 'OpenVPN', value: n(2), sub: 'Servers: ' + n(1) + ' · not answering: ' + n(1)},
    {cls: 'ok', key: 'IPsec', value: n(3), sub: 'Connections: ' + n(3)},
    {cls: 'ok', key: 'WireGuard', value: n(3), sub: 'Instances: ' + n(2) + ' · Peers: ' + n(5)}]);
check('without os-xgs-npu: said; the line for a user who may see nothing not shown',
    [element('wo-alone').shown, element('wo-xgs').shown, element('wo-none').shown], [true, false, false]);

grid.options.responseHandler({
    rows: [], xgs: true, sources: [
        {service: 'portal', state: 'not_running', why: 'no_zone', count: 0},
        {service: 'openvpn', state: 'error', why: 'failed', count: 0},
        {service: 'ipsec', state: 'not_running', why: 'not_active', count: 0},
        {service: 'wireguard', state: 'hidden'}
    ]
});
check('not running grey, with why; an error red, with the service\'s own sentence; hidden grey, saying so', cards(), [
    {cls: '', key: 'Captive Portal', value: 'not running', sub: 'No zone is on.'},
    {cls: 'bad', key: 'OpenVPN', value: 'error', sub: 'No server instance answered.'},
    {cls: '', key: 'IPsec', value: 'not running', sub: 'strongSwan is not running.'},
    {cls: '', key: 'WireGuard', value: '-', sub: 'Not shown: you may not open its page.'}]);
check('with os-xgs-npu: said', [element('wo-xgs').shown, element('wo-alone').shown], [true, false]);
/* Disconnect switched off by the self-check, or its switch not done yet: said above the sessions, and gone once it is on */
const held = ['off', 'late', null].map(function (how) {
    grid.options.responseHandler({rows: [], xgs: true, selfcheck: how, sources: []});
    return [element('wo-held').shown, (element('wo-held').text || '').slice(0, 60)];
});
check('Disconnect as the self-check has it: said above the sessions while it is off', held, [
    [true, 'Disconnect: switched off by the self-check: something it rel'],
    [true, 'Disconnect: not yet switched off, or on again, by the self-c'], [false, '']]);
check('... above the grid, not in it', volt.indexOf('id="wo-held"') > 0 && volt.indexOf('id="wo-held"') < volt.indexOf('id="grid-sessions"'), true);

grid.options.responseHandler({
    rows: [], xgs: false, sources: [
        {service: 'portal', state: 'error', why: 'unreadable', text: 'Execute error', count: 0},
        {service: 'openvpn', state: 'not_running', why: 'stopped', count: 0},
        {service: 'ipsec', state: 'error', why: 'timeout', count: 0},
        {service: 'wireguard', state: 'error', why: 'something new', text: 'a &lt;b&gt; tag', count: 0}
    ]
});
check('an error with the service\'s first line after the reason; a reason not known: only the line, as text',
    cards().map(c => c.sub), ['Its answer could not be read. Execute error', 'The service is stopped.',
        'It did not answer in time.', 'a <b> tag']);
const stopped_reading = {
    rows: [], xgs: false, sources: [
        {service: 'portal', state: 'stopped', count: 2, zones: 1},
        {service: 'openvpn', state: 'running', count: 0, servers: 1, failed: 0},
        {service: 'ipsec', state: 'running', count: 0, connections: 0},
        {service: 'wireguard', state: 'not_running', why: 'no_instance', count: 0}
    ]
};
grid.options.responseHandler(stopped_reading);
check('the captive portal stopped, the clients it let in still passing: amber, their count, what that means',
    cards()[0], {cls: 'warn', key: 'Captive Portal', value: n(2),
        sub: 'Stopped: the clients it let in still pass, nobody new can log in, and no timeout ends them.'});
grid.options.responseHandler({rows: [], xgs: false, sources: ['portal', 'openvpn', 'ipsec', 'wireguard'].map(s => ({service: s, state: 'hidden'}))});
check('a user who may open none of the four pages: said', element('wo-none').shown, true);
grid.options.responseHandler(null);
check('no answer the page can read: the four cards red, saying so; nothing said of os-xgs-npu',
    [cards().map(c => [c.cls, c.value, c.sub]), element('wo-none').shown, element('wo-xgs').shown, element('wo-alone').shown],
    [[['bad', 'error', 'The reading of the services failed.'], ['bad', 'error', 'The reading of the services failed.'],
        ['bad', 'error', 'The reading of the services failed.'], ['bad', 'error', 'The reading of the services failed.']],
    false, false, false]);

/* a request of the grid's that fails - HTTP 403, 500, a timeout, a page that is not JSON - never reaches responseHandler */
grid.options.responseHandler(running);
ajaxError({}, {status: 500}, {url: '/api/whoisonline/sessions/disconnect'});
check('another request of the page failing: the cards as they were', cards().map(c => c.cls), ['ok', 'ok', 'ok', 'ok']);
ajaxError({}, {status: 403}, {url: '/api/whoisonline/sessions/search'});
check('the grid\'s request failing: the four cards say the reading failed, not an ellipsis left',
    cards().map(c => [c.cls, c.value, c.sub]), [['bad', 'error', 'The reading of the services failed.'],
        ['bad', 'error', 'The reading of the services failed.'], ['bad', 'error', 'The reading of the services failed.'],
        ['bad', 'error', 'The reading of the services failed.']]);

/* the In and Out columns' help: what each service counts, on their headers */
const kind = 'In is what came from the user or peer, and Out what went to it, each as its service counts it: the captive ' +
    'portal the client\'s IP traffic, with what the coprocessor carried where os-xgs-npu\'s portal overlay runs; OpenVPN its ' +
    'encrypted link; IPsec the session\'s security associations; WireGuard the peer\'s transfer.';
check('the In and Out headers: their own title, the kind of each count as their help',
    [grid.options.headerFormatters.bytes_in({id: 'bytes_in', title: 'In'}),
        grid.options.headerFormatters.bytes_out({id: 'bytes_out', title: 'Out'})],
    ['<span title="' + escape(kind) + '">In</span>', '<span title="' + escape(kind) + '">Out</span>']);
check('a header\'s title written as text', grid.options.headerFormatters.bytes_in({id: 'bytes_in', title: '<b>In</b>'}),
    '<span title="' + escape(kind) + '">&lt;b&gt;In&lt;/b&gt;</span>');

/* the grid's requests: the first - the page opening - asks for the services read afresh, the next (a search,
   a sort, another page) use configd's reading of the last 5 s */
element('service_filter').props.value = [];
check('the grid\'s first request, as the page opens: the services read afresh', grid.options.requestHandler({current: 1}),
    {current: 1, fresh: 1});
check('no service chosen: the request as it was - a search, a sort or a page: no fresh reading',
    grid.options.requestHandler({current: 1, searchPhrase: 'ali'}), {current: 1, searchPhrase: 'ali'});
element('service_filter').props.value = ['ipsec', 'wireguard'];
check('services chosen: sent', grid.options.requestHandler({current: 1}), {current: 1, service: ['ipsec', 'wireguard']});
const before = element('grid-sessions').reloads || 0;
element('service_filter').handlers.change();
check('a change of the filter reads the grid again, from the same reading', [element('grid-sessions').reloads,
    grid.options.requestHandler({current: 1}).fresh], [before + 1, undefined]);

/* the formatters */
const f = grid.options.formatters;
/* what the API gives comes escaped (htmlspecialchars); markup in it is shown, never run */
const alice = {service: 'portal', where: '0', where_name: 'Guests &amp; visitors', id: 'fXoDd0Y3NqMmkrPkDAqguQ==',
    user: 'alice&lt;img src=x onerror=alert(1)&gt;', kind: '', address: '192.0.2.10', since: 1795011879, handshake: null,
    bytes_in: 14495162811, bytes_out: 10861661, link: '/ui/captiveportal/session', can_disconnect: true};
check('service: its name', [f.service({}, alice), f.service({}, {service: 'ipsec'})], ['Captive Portal', 'IPsec']);
check('a service not known: written as text', f.service({}, {service: '<b>x</b>'}), '&lt;b&gt;x&lt;/b&gt;');
check('where: the name, as text', f.text({id: 'where_name'}, alice), 'Guests &amp; visitors');
check('user: markup in a name written as text', f.user({id: 'user'}, alice), 'alice&lt;img src=x onerror=alert(1)&gt;');
check('user: an allowed address and an allowed MAC address of the zone, muted; none at all',
    [f.user({}, {user: '', kind: 'address'}), f.user({}, {user: '', kind: 'mac'}), f.user({}, {user: '', kind: ''})],
    ['<span class="text-muted">allowed address</span>', '<span class="text-muted">allowed MAC address</span>', '-']);
check('address: as text; none', [f.text({id: 'address'}, alice), f.text({id: 'address'}, {address: ''})], ['192.0.2.10', '-']);
check('since: the start, in the reader\'s own time', f.since({}, alice), escape(new Date(1795011879 * 1000).toLocaleString()));
check('since: a WireGuard peer has none - its last handshake, muted', f.since({}, {since: null, handshake: 1795012270}),
    '<span class="text-muted">last handshake ' + escape(new Date(1795012270 * 1000).toLocaleString()) + '</span>');
check('since: nothing known', f.since({}, {since: null, handshake: null}), '-');
check('bytes: in decimal units', [f.bytes({id: 'bytes_in'}, alice), f.bytes({id: 'bytes_out'}, alice), f.bytes({id: 'x'}, {x: 999}),
    f.bytes({id: 'x'}, {x: 0})], [(14.5).toLocaleString() + ' GB', (10.9).toLocaleString() + ' MB', '999 B', '0 B']);
check('page: a link to the service\'s own page', f.page({}, {link: '/ui/openvpn/status#search=udp4%3A203.0.113.7%3A51234'}),
    '<a href="/ui/openvpn/status#search=udp4%3A203.0.113.7%3A51234"><i class="fa fa-fw fa-external-link"></i><span> Open</span></a>');
check('page: a quote in a link kept inside the attribute', f.page({}, {link: '/ui/x" onmouseover="alert(1)'})
    .indexOf('href="/ui/x&quot; onmouseover=&quot;alert(1)"') > 0, true);
check('page: none', f.page({}, {link: ''}), '-');

/* Disconnect */
const disconnect = grid.commands.disconnect;
check('Disconnect: offered where the API says the user may, not elsewhere',
    [disconnect.filter({getData: () => alice}), disconnect.filter({getData: () => ({can_disconnect: false})})], [true, false]);
asked.length = 0;
const dave = {service: 'openvpn', where: 'f4c2b6a0-3d1e-4c5b-9a8f-0e1d2c3b4a59', id: 'udp4:203.0.113.7:51234', user: 'dave',
    can_disconnect: true};
disconnect.method({}, {getData: () => dave});
check('Disconnect: asked first, nothing sent', [dialogs.length, asked.length, dialogs[0].btnOKLabel], [1, 0, 'Disconnect']);
check('Disconnect: what the dialog says', [dialogs[0].title, dialogs[0].message], ['Disconnect this session',
    'The session ends now, by its service&#039;s own action. The user can log in or connect again.']);
dialogs[0].callback(false);
check('Disconnect: not confirmed, nothing sent', asked.length, 0);
answers['/api/whoisonline/sessions/disconnect'] = {status: 'disconnected', dropped: 2, released: 2, left: 0};
let reloads = element('grid-sessions').reloads || 0;
dialogs[0].callback(true);
check('Disconnect: the service, the instance and the id as they are, sent', asked[0],
    ['POST', '/api/whoisonline/sessions/disconnect', {service: 'openvpn', where: 'f4c2b6a0-3d1e-4c5b-9a8f-0e1d2c3b4a59',
        id: 'udp4:203.0.113.7:51234'}]);
check('Disconnect done: no alert, the grid and the cards read again', [alerts.length, element('grid-sessions').reloads], [0, reloads + 1]);
check('after a Disconnect: the services read afresh, once', [grid.options.requestHandler({current: 1}).fresh,
    grid.options.requestHandler({current: 1}).fresh], [1, undefined]);
check('Disconnect: the spinner beside Refresh while it runs, gone after', element('wo-progress').classes, []);
let spinning = null;
answers['/api/whoisonline/sessions/disconnect'] = {status: 'disconnected'};
const realCall = ajaxCall;
ajaxCall = function (url, data, callback) {
    spinning = element('wo-progress').classes.slice();
    realCall(url, data, callback);
};
disconnect.method({}, {getData: () => dave});
dialogs[dialogs.length - 1].callback(true);
ajaxCall = realCall;
check('Disconnect: the spinner shown while the call is out', spinning, ['fa', 'fa-spinner', 'fa-pulse']);
asked.length = 0;
asked.length = 0;
disconnect.method({}, {getData: () => ({service: 'portal', where: '0', id: 'l+s0/4l3klp1CfiOVdeXuA==', can_disconnect: true})});
answers['/api/whoisonline/sessions/disconnect'] = {status: 'gone'};
dialogs[dialogs.length - 1].callback(true);
check('a portal session\'s id sent as it is, its zone; one gone in between: no alert', [asked[0][2], alerts.length],
    [{service: 'portal', where: '0', id: 'l+s0/4l3klp1CfiOVdeXuA=='}, 0]);
for (const answer of [{status: 'refused'}, {status: 'failed'}, undefined]) {
    alerts.length = 0;
    disconnect.method({}, {getData: () => alice});
    answers['/api/whoisonline/sessions/disconnect'] = answer;
    reloads = element('grid-sessions').reloads;
    dialogs[dialogs.length - 1].callback(true);
    check('Disconnect ' + JSON.stringify(answer) + ': said, and the grid read again', [alerts.length,
        alerts.length ? alerts[0].message : null, element('grid-sessions').reloads], [1, 'It could not be disconnected.', reloads + 1]);
}
/* a service whose answer could not be read: named, with why, as its card says it */
for (const [row, answer, message] of [
    [alice, {status: 'failed', why: 'unreadable', text: 'Execute error', left: 0},
        'It could not be disconnected. Captive Portal: Its answer could not be read. Execute error'],
    [alice, {status: 'failed', why: 'timeout', left: 0}, 'It could not be disconnected. Captive Portal: It did not answer in time.'],
    [dave, {status: 'failed', why: 'unreadable', left: 0}, 'It could not be disconnected. OpenVPN: Its answer could not be read.'],
    [dave, {status: 'failed', why: 'unreadable', text: '<b>x</b>', left: 0},
        'It could not be disconnected. OpenVPN: Its answer could not be read. &lt;b&gt;x&lt;/b&gt;'],
    [dave, {status: 504, why: 'unreadable'}, 'It could not be disconnected.']]) {
    alerts.length = 0;
    disconnect.method({}, {getData: () => row});
    answers['/api/whoisonline/sessions/disconnect'] = answer;
    dialogs[dialogs.length - 1].callback(true);
    check('Disconnect ' + JSON.stringify(answer) + ' of ' + row.service + ': said with what the service answered',
        alerts.length ? [alerts[0].type, alerts[0].message] : null, ['danger', message]);
}
/* OpenVPN's answers: a client found only by a common name others share, or one the kill cannot take */
for (const [answer, type, message] of [
    [{status: 'refused', why: 'shared', clients: 2, left: 0}, 'danger', 'Not disconnected: OpenVPN finds this client only by ' +
        'its certificate&#039;s common name, which ' + n(2) + ' clients of the instance share, and its kill would end them all.'],
    [{status: 'refused', why: 'name', left: 0}, 'danger', 'Not disconnected: OpenVPN finds this client only by its ' +
        'certificate&#039;s common name, which its kill cannot take - a name with a colon, or longer than 127 bytes.'],
    [{status: 'refused', why: 'selfcheck', left: 0}, 'warning', 'Disconnect: switched off by the self-check: something it relies on ' +
        'in OPNsense changed. It is switched on again when a later check passes: every hour, and at the next boot or update.'],
    [{status: 'disconnected', by: 'name', clients: 3, left: 0}, 'warning', 'Disconnected by its certificate&#039;s common ' +
        'name: OpenVPN ended ' + n(3) + ' clients of the instance that had it.'],
    [{status: 'disconnected', by: 'name', clients: 1, left: 0}, null, null],
    [{status: 'disconnected', by: 'address', clients: 1, left: 0}, null, null]]) {
    alerts.length = 0;
    disconnect.method({}, {getData: () => dave});
    answers['/api/whoisonline/sessions/disconnect'] = answer;
    dialogs[dialogs.length - 1].callback(true);
    check('Disconnect ' + JSON.stringify(answer) + ': ' + (type ? 'said as such' : 'nothing more to say'),
        alerts.length ? [alerts[0].type, alerts[0].message] : null, type ? [type, message] : null);
}
/* the captive portal stopped: a login disconnected cannot log in again until it starts */
const usual = 'The session ends now, by its service&#039;s own action. The user can log in or connect again.';
grid.options.responseHandler(stopped_reading);
disconnect.method({}, {getData: () => alice});
check('a login of a stopped captive portal: the dialog says nobody can log in again until it starts',
    dialogs[dialogs.length - 1].message, 'The session ends now, by the captive portal&#039;s own action. The captive ' +
    'portal is stopped: nobody can log in again until it starts.');
disconnect.method({}, {getData: () => dave});
check('an OpenVPN client meanwhile: the dialog as ever', dialogs[dialogs.length - 1].message, usual);
grid.options.responseHandler(running);
disconnect.method({}, {getData: () => alice});
check('the portal running again: the dialog as ever', dialogs[dialogs.length - 1].message, usual);
alerts.length = 0;
answers['/api/whoisonline/sessions/disconnect'] = {status: 'disconnected', dropped: 1, released: 0, left: 1};
dialogs[dialogs.length - 1].callback(true);
check('a portal session one of whose addresses the zone still lets through after the wait: said',
    alerts.length ? [alerts[0].type, alerts[0].message] : null, ['warning', 'Disconnected, but the zone still lets ' + n(1) +
    ' of its addresses through, until the captive portal&#039;s background process takes them out: at its next round, ' +
    'or when the portal starts again.']);

/* Refresh */
grid.options.requestHandler({current: 1});
reloads = element('grid-sessions').reloads;
element('refreshAct').handlers.click();
check('Refresh: the grid read again, and the cards with it, the services afresh', [element('grid-sessions').reloads,
    grid.options.requestHandler({current: 1}).fresh, grid.options.requestHandler({current: 1}).fresh], [reloads + 1, 1, undefined]);
element('grid-sessions-refresh-button').handlers.click();
check('the grid\'s own Refresh in its header: the same - read again, afresh', [element('grid-sessions').reloads,
    grid.options.requestHandler({current: 1}).fresh], [reloads + 2, 1]);

/* the line under an empty grid: why nobody is listed, only for the whole list */
const nobody = 'Nobody is connected now through these services.';
const idle = 'None of these services runs now, so nobody is connected through them: each card says why.';
const empty_line = () => [element('wo-empty').shown, element('wo-empty').text];
element('service_filter').props.value = [];
grid.options.requestHandler({current: 1});
grid.options.responseHandler(Object.assign({}, running, {rows: []}));
check('nobody listed while services run: said', empty_line(), [true, nobody]);
grid.options.responseHandler({rows: [], sources: [{service: 'portal', state: 'not_running', why: 'no_zone'},
    {service: 'openvpn', state: 'not_running'}, {service: 'ipsec', state: 'not_running'}, {service: 'wireguard', state: 'hidden'}]});
check('no service running: said, the cards say why', empty_line(), [true, idle]);
grid.options.responseHandler({rows: [], sources: [{service: 'portal', state: 'running', count: 0},
    {service: 'openvpn', state: 'error', why: 'failed'}]});
check('one service unread, another running with nobody: no line, its sessions are not known',
    element('wo-empty').shown, false);
grid.options.responseHandler({rows: [], sources: [{service: 'portal', state: 'not_running', why: 'no_zone'},
    {service: 'openvpn', state: 'error', why: 'failed'}]});
check('one service unread, the other not running: no line either', element('wo-empty').shown, false);
grid.options.responseHandler({rows: [], sources: [{service: 'portal', state: 'stopped', count: 0}]});
check('the captive portal stopped counts as running for the line', empty_line(), [true, nobody]);
grid.options.responseHandler({rows: [], sources: [{service: 'portal', state: 'hidden'}, {service: 'openvpn', state: 'hidden'}]});
check('every service hidden: no line, the warning above says it', element('wo-empty').shown, false);
grid.options.responseHandler(Object.assign({}, running, {rows: [{key: 'a', service: 'portal'}]}));
check('a row listed: no line', element('wo-empty').shown, false);
grid.options.requestHandler({current: 1, searchPhrase: 'zzz'});
grid.options.responseHandler(Object.assign({}, running, {rows: []}));
check('a search that found nothing: no line', element('wo-empty').shown, false);
element('service_filter').props.value = ['ipsec'];
grid.options.requestHandler({current: 1});
grid.options.responseHandler(Object.assign({}, running, {rows: []}));
check('a filter by service that found nothing: no line', element('wo-empty').shown, false);
element('service_filter').props.value = [];
grid.options.requestHandler({current: 1});
grid.options.responseHandler(Object.assign({}, running, {rows: []}));
check('the whole list empty again: the line back', element('wo-empty').shown, true);
grid.options.responseHandler({error: 'x'});
check('an answer with no rows: no line', element('wo-empty').shown, false);
grid.options.responseHandler(Object.assign({}, running, {rows: []}));
element('refreshAct').handlers.click();
check('Refresh: the line hidden until the new answer', element('wo-empty').shown, false);

/* the full help: OPNsense's own switch and blocks, the explanations kept in them */
check('the bar has OPNsense\'s full help switch', /id="show_all_help_sessions"/.test(volt), true);
check('the explanations are help blocks, hidden until the switch', (volt.match(/class="hidden text-muted ui-note" data-for="help_for_sessions"/g) || []).length, 4);
check('About six columns shown: In, Out and Page in the column chooser',
    ['bytes_in', 'bytes_out', 'link'].map(c => new RegExp('data-column-id="' + c + '"[^>]*data-visible="false"').test(volt)), [true, true, true]);

console.log(failed ? failed + ' of ' + checks + ' checks failed' : checks + ' checks passed');
process.exit(failed ? 1 : 0);
