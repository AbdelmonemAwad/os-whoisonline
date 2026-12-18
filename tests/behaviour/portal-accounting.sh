#!/bin/sh
#-
# SPDX-License-Identifier: BSD-2-Clause
# Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
# Origin: os-whoisonline (https://github.com/AbdelmonemAwad/os-whoisonline). These lines bind every
# copy of this file and every work made from it or from any part of it, whole or in excerpt: a port,
# a translation into any human or programming language, a rewording, a restructuring or a rewrite,
# and anything an automated system - a machine-learning model, a code or text generator - produces
# with this file or any part of it as its input. Each such work keeps these lines and the
# BSD-2-Clause licence text, as the licence's first condition requires. Removing, shortening or
# rewording these lines, or presenting such a work without them, infringes the author's copyright.
#
# behaviour: the captive portal's accounting, OPNsense's own (scripts/captiveportal/lib/ipfw.py) on the
#            ipfw rules its template writes for a zone, counts a client's traffic by its direction: in_bytes
#            what the client sent, out_bytes what it was sent - the session's bytes_in and bytes_out - each
#            whole packets, once or, on a path the rules count on both interfaces, twice
# relies:    src/opnsense/scripts/whoisonline/sessions.py, the portal's rows: its bytes_in and bytes_out
#            taken as they are, "in" what came from the user and "out" what went to it, as for OpenVPN,
#            IPsec and WireGuard
# needs:     a kernel with VIMAGE, ipfw loaded (as it is wherever the captive portal or the shaper runs; the
#            test never loads it), if_epair loaded or loadable, jail, jexec, nc, ipfw, python3, and
#            OPNsense's captive portal scripts (CP_SCRIPTS, /usr/local/opnsense/scripts/captiveportal)
# restore:   takes away the three jails and the two epair pairs the test made, and unloads if_epair when
#            the test loaded it; the appliance's own ipfw rules, tables, interfaces and config.xml are not
#            touched at any step
#
# The traffic is made, not found: three vnet jails on two epair links - a client, a router with an ipfw of
# its own, and a server. The router's ipfw holds what OPNsense's template (templates/OPNsense/IPFW/ipfw.conf)
# writes for one zone on the client's side - the zone's lookup, 60000's return, the pass - and then
# OPNsense's own IPFW.add_accounting() puts the client in, as the portal does for a session. The client
# sends UP_K thousand bytes and the server DOWN_K thousand back, and OPNsense's own
# IPFW.list_accounting_info() is read. The counts are of whole packets - headers and acknowledgements - so
# each is above what was sent, the smaller by up to a quarter. The template sends only the zone's interface
# to the accounting rules, and lets a packet that leaves by another fall through to them: with no NAT on the
# way, as here, a routed packet is counted on both interfaces, each count twice what one would be - which
# the plugin shows as OPNsense's own Sessions page does, and is said, not judged. Read the wrong way round,
# in_bytes would be a quarter of out_bytes, not four times it. CP_SCRIPTS is for a run on a FreeBSD box
# that is not OPNsense, with OPNsense's files put beside it.
# Sent by os-xgs-npu's tools/behaviour/run.py, STEP set to state, test and restore.

UP_K=4000
DOWN_K=1000
PORT=5001
ZONE=1
CLIENT=192.0.2.2
ROUTER_C=192.0.2.1
ROUTER_S=198.51.100.1
SERVER=198.51.100.2
CP=${CP_SCRIPTS:-/usr/local/opnsense/scripts/captiveportal}
PYTHON=/usr/local/bin/python3
JC=bt_who_c
JR=bt_who_r
JS=bt_who_s
W=/tmp/os-whoisonline-behaviour-${BEHAVIOUR:-portal-accounting}

# The test could not be measured: not a verdict on OPNsense.
broken() {
	echo "could not measure: $*"
	exit 3
}

# OPNsense's accounting did not do what the plugin relies on.
differs() {
	echo "differs: $*"
	exit 1
}

# OPNsense's own accounting library, run in the router's jail against the router's ipfw.
portal() {
	jexec ${JR} ${PYTHON} -I -c "import sys, json
sys.path.insert(0, '${CP}')
from lib.ipfw import IPFW
$1"
}

# The server's job, should the step end before it does, stopped and waited for: timeout(1) on the box
# waits for every process the step started, and run.py --local for every one that holds its output.
stop_jobs() {
	jls -j ${JS} jid > /dev/null 2>&1 && jexec ${JS} pkill -9 -x nc > /dev/null 2>&1
	jls -j ${JS} jid > /dev/null 2>&1 && jexec ${JS} pkill -9 -x dd > /dev/null 2>&1
	wait
}

case ${STEP:-} in
state)
	for j in ${JC} ${JR} ${JS}; do
		if jls -j "${j}" jid > /dev/null 2>&1; then
			echo "a jail ${j} is there already: a run before this one was not put back"
			exit 3
		fi
	done
	[ -s "${W}/epairs" ] && { echo "${W}/epairs is there already: a run before this one was not put back"; exit 3; }
	lacks=""
	[ "$(sysctl -n kern.features.vimage 2> /dev/null)" = 1 ] || lacks="${lacks} VIMAGE"
	kldstat -q -m ipfw || lacks="${lacks} ipfw(loaded)"
	for c in jail jexec jls nc ipfw ${PYTHON}; do
		command -v "${c}" > /dev/null || lacks="${lacks} ${c}"
	done
	[ -f "${CP}/lib/ipfw.py" ] || lacks="${lacks} ${CP}/lib/ipfw.py"
	if kldstat -q -m if_epair; then
		epair=loaded
	elif [ -f /boot/kernel/if_epair.ko ]; then
		epair=loadable
	else
		lacks="${lacks} if_epair"
	fi
	if [ -n "${lacks}" ]; then
		echo "this appliance lacks:${lacks}"
		exit 2
	fi
	mkdir -p "${W}" && echo "${epair}" > "${W}/if_epair" || exit 3
	echo "kept: if_epair ${epair} before the test"
	;;
test)
	[ -f "${W}/if_epair" ] || broken "state kept nothing in ${W}"
	if [ "$(cat "${W}/if_epair")" = loadable ]; then
		kldload if_epair || broken "kldload if_epair"
	fi
	: > "${W}/epairs"
	for n in 1 2; do
		e=$(ifconfig epair create) || broken "ifconfig epair create"
		echo "${e%a}" >> "${W}/epairs"
	done
	set -- $(cat "${W}/epairs")
	L1=$1
	L2=$2
	for j in ${JC} ${JR} ${JS}; do
		jail -c name="${j}" host.hostname="${j}" path=/ vnet=new persist > /dev/null || broken "jail -c ${j}"
	done
	ifconfig "${L1}a" vnet ${JC} && ifconfig "${L1}b" vnet ${JR} &&
	    ifconfig "${L2}a" vnet ${JR} && ifconfig "${L2}b" vnet ${JS} || broken "giving the jails their links"
	# each jail's ipfw is its own; the client's and the server's pass everything, whatever the default
	for j in ${JC} ${JS}; do
		jexec ${j} ipfw -q add 65000 allow ip from any to any || broken "the ${j} jail's ipfw"
	done
	jexec ${JC} ifconfig "${L1}a" inet ${CLIENT}/24 up &&
	    jexec ${JC} route -q add default ${ROUTER_C} > /dev/null || broken "the client's address"
	jexec ${JS} ifconfig "${L2}b" inet ${SERVER}/24 up &&
	    jexec ${JS} route -q add default ${ROUTER_S} > /dev/null || broken "the server's address"
	jexec ${JR} ifconfig "${L1}b" inet ${ROUTER_C}/24 up &&
	    jexec ${JR} ifconfig "${L2}a" inet ${ROUTER_S}/24 up &&
	    jexec ${JR} sysctl -q net.inet.ip.forwarding=1 > /dev/null || broken "the router's addresses"
	# as OPNsense's ipfw.conf writes it for zone ZONE on the client's interface: the localhost skips, the
	# zone's accounting lookup both ways, 60000's return, the pass and the block
	{
		echo "add 201 skipto 60000 ipv4 from 127.0.0.0/8 to any"
		echo "add 203 skipto 60000 ipv4 from any to 127.0.0.0/8"
		echo "add $((3000 + ZONE)) skipto tablearg ip from table(${ZONE}) to any via ${L1}b"
		echo "add $((3000 + ZONE)) skipto tablearg ip from any to table(${ZONE}) via ${L1}b"
		echo "add 60000 return via any"
		echo "add 65533 pass ip from any to any"
		echo "add 65534 deny all from any to any"
	} > "${W}/ipfw.rules"
	jexec ${JR} ipfw -q "${W}/ipfw.rules" || broken "the router's ipfw rules"
	# the client let in and counted, as the portal does it for a session
	portal "IPFW.add_accounting(${ZONE}, ['${CLIENT}'])" || broken "OPNsense's IPFW.add_accounting()"
	rule=$(portal "print((IPFW.list_accounting_info().get('${CLIENT}') or {}).get('rule', ''))")
	[ -n "${rule}" ] || broken "OPNsense's IPFW.add_accounting() made no accounting rule for ${CLIENT}"
	jexec ${JR} ipfw list > "${W}/ipfw.list" 2>&1
	cat "${W}/ipfw.list"

	trap stop_jobs EXIT
	jexec ${JS} sh -c "dd if=/dev/zero bs=1000 count=${DOWN_K} 2> /dev/null |
	    nc -N -l ${SERVER} ${PORT} > ${W}/server.in" < /dev/null 2> /dev/null &
	server=$!
	i=0
	until jexec ${JS} sockstat -4 -l -p ${PORT} 2> /dev/null | grep -q "${SERVER}:${PORT}"; do
		i=$((i + 1))
		[ ${i} -le 25 ] || break
		kill -0 ${server} 2> /dev/null || broken "the server's nc ended before the client came"
		sleep 0.2
	done
	jexec ${JC} sh -c "dd if=/dev/zero bs=1000 count=${UP_K} 2> /dev/null |
	    nc -N -w 20 ${SERVER} ${PORT} > ${W}/client.in" < /dev/null 2> /dev/null || broken "the client's nc"
	i=0
	while kill -0 ${server} 2> /dev/null; do
		i=$((i + 1))
		[ ${i} -le 100 ] || broken "the server's nc did not end"
		sleep 0.2
	done
	up=$((UP_K * 1000))
	down=$((DOWN_K * 1000))
	got_s=$(stat -f %z "${W}/server.in")
	got_c=$(stat -f %z "${W}/client.in")
	[ "${got_s}" = ${up} ] && [ "${got_c}" = ${down} ] ||
	    broken "the transfer: the server took ${got_s} of ${up} bytes, the client ${got_c} of ${down}"

	counts=$(portal "a = IPFW.list_accounting_info().get('${CLIENT}') or {}
print(a.get('in_bytes', ''), a.get('out_bytes', ''))") || broken "OPNsense's IPFW.list_accounting_info()"
	set -- ${counts}
	in=${1:-}
	out=${2:-}
	[ -n "${in}" ] && [ -n "${out}" ] || broken "OPNsense's IPFW.list_accounting_info() gave no counts for ${CLIENT}: ${counts}"
	echo "sent ${up} bytes up and ${down} down; the portal's accounting: in_bytes ${in}, out_bytes ${out} (rule ${rule})"
	# how many times a count holds what was sent: 1 or 2, each up to a quarter more; else nothing
	counted() {
		for k in 1 2; do
			[ "$1" -ge $(($2 * k)) ] && [ "$1" -le $(($2 * k + $2 * k / 4)) ] && { echo ${k}; return; }
		done
	}
	ti=$(counted ${in} ${up})
	to=$(counted ${out} ${down})
	[ -n "${ti}" ] || differs "in_bytes ${in} is not what the client sent (${up} bytes, once or twice, up to a quarter more)"
	[ -n "${to}" ] || differs "out_bytes ${out} is not what the client was sent (${down} bytes, once or twice, up to a quarter more)"
	[ "${ti}" = "${to}" ] || differs "in_bytes counted ${ti} time(s) and out_bytes ${to}: the two directions counted unlike"
	echo "in_bytes is what the client sent, out_bytes what it was sent; on this path without NAT each counted ${ti} time(s)"
	;;
restore)
	left=""
	pairs=$(cat "${W}/epairs" 2> /dev/null)
	for p in ${pairs}; do
		for e in "${p}a" "${p}b"; do
			ifconfig "${e}" > /dev/null 2>&1 && continue
			for j in ${JC} ${JR} ${JS}; do
				ifconfig "${e}" -vnet "${j}" > /dev/null 2>&1 && break
			done
		done
	done
	for j in ${JS} ${JR} ${JC}; do
		jls -j "${j}" jid > /dev/null 2>&1 || continue
		jail -r "${j}" > /dev/null 2>&1 || left="${left} jail ${j}"
	done
	for p in ${pairs}; do
		ifconfig "${p}a" > /dev/null 2>&1 || continue
		ifconfig "${p}a" destroy || left="${left} ${p}"
	done
	if [ "$(cat "${W}/if_epair" 2> /dev/null)" = loadable ] && kldstat -q -m if_epair; then
		if ifconfig -l | tr ' ' '\n' | grep -q '^epair'; then
			left="${left} if_epair (an epair not the test's is there)"
		else
			kldunload if_epair || left="${left} if_epair"
		fi
	fi
	if [ -n "${left}" ]; then
		echo "not put back:${left}"
		exit 1
	fi
	rm -rf "${W}"
	echo "put back: no jail, no epair and no directory of the test's left"
	;;
*)
	echo "STEP must be state, test or restore"
	exit 64
	;;
esac
