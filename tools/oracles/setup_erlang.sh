#!/bin/sh
# Install what the Erlang/OTP oracle adapter (erlang_oracle.py) needs:
#   erl, escript, the compiler application   -> erlang-base
#   the asn1 application (asn1ct + asn1rt)   -> erlang-asn1
# Tested with Ubuntu 24.04 (OTP 25.3.2.8, asn1 5.0.21.1).  Run as root.
set -e

if command -v erl >/dev/null 2>&1 && \
   erl -noshell -eval 'case code:lib_dir(asn1) of {error,_} -> halt(1); _ -> halt(0) end.' ; then
    :
else
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -q || true
    apt-get install -y --no-install-recommends erlang-base erlang-asn1
fi

erl -noshell -eval '
    application:load(asn1),
    {ok, V} = application:get_key(asn1, vsn),
    io:format("OTP ~s, erts ~s, asn1 ~s~n",
              [erlang:system_info(otp_release), erlang:system_info(version), V]),
    halt().'
