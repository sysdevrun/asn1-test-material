#!/usr/bin/env escript
%%! -noinput
%% Helper of erlang_oracle.py: compiles one ASN.1 module with asn1ct (uper back end)
%% and runs all vectors of that module in this one Erlang VM.
%%
%%   erlang_driver.escript version
%%       prints "<OTP release> <erts version> <asn1 version>"
%%
%%   erlang_driver.escript process <Asn1File> <OutDir> <Module> <records|maps>
%%                                 <compile|nocompile> <WorkFile> <ResultFile>
%%       records|maps  selects the options given to asn1ct:compile/2: [uper] or
%%                     [uper, maps] (see erlang_oracle.py for the reasons)
%%       WorkFile    term_to_binary of  [{Id, Type, Encode, Decode}]
%%                       Id      binary()
%%                       Type    atom()                       type name
%%                       Encode  none | {value, term()}       term to pass to Mod:encode/2
%%                       Decode  none | {bytes, binary()}     data to pass to Mod:decode/2
%%       ResultFile  term_to_binary of
%%                       {compile_error, binary()}
%%                     | {ok, [{Id, EncodeResult, DecodeResult}]}
%%                       EncodeResult  none | {ok, binary()} | {error, binary()}
%%                       DecodeResult  none | {ok, term()}   | {error, binary()}
%%
%% Everything asn1ct prints (warnings, error messages) goes to stdout, which the
%% Python side captures.
-mode(compile).

%% One encode or decode call may not take longer than this, nor use more heap.
-define(CALL_TIMEOUT, 120000).
-define(MAX_HEAP_WORDS, 268435456).            % 2 GB on a 64 bit VM

main(["version"]) ->
    _ = application:load(asn1),
    Vsn = case application:get_key(asn1, vsn) of
              {ok, V} -> V;
              _ -> "unknown"
          end,
    io:format("~s ~s ~s~n", [erlang:system_info(otp_release), erlang:system_info(version), Vsn]);
main(["process", Asn1File, OutDir, ModStr, Mode, CompileFlag, WorkFile, ResultFile]) ->
    Mod = list_to_atom(ModStr),
    Result =
        case compile(CompileFlag, Asn1File, OutDir, options(Mode)) of
            ok ->
                true = code:add_patha(OutDir),
                case code:load_file(Mod) of
                    {module, Mod} ->
                        {ok, Bin} = file:read_file(WorkFile),
                        Jobs = binary_to_term(Bin),
                        {ok, [run_job(Mod, J) || J <- Jobs]};
                    Error ->
                        {compile_error, fmt("cannot load generated module: ~0P", [Error, 30])}
                end;
            {error, Msg} ->
                {compile_error, Msg}
        end,
    ok = file:write_file(ResultFile, term_to_binary(Result));
main(_) ->
    io:format(standard_error, "usage: see the comment at the top of this file~n", []),
    halt(2).

%% Options given to asn1ct:compile/2 (documented in erlang_oracle.py).
options("records") -> [uper];
options("maps") -> [uper, maps].

compile("nocompile", _Asn1File, _OutDir, _Options) ->
    ok;
compile("compile", Asn1File, OutDir, Options) ->
    try asn1ct:compile(Asn1File, Options ++ [{outdir, OutDir}]) of
        ok -> ok;
        Other -> {error, fmt("~0P", [Other, 40])}
    catch
        Class:Reason:Stk ->
            {error, fmt("asn1ct crashed: ~p:~0P at ~0P", [Class, Reason, 30, top(Stk), 10])}
    end.

run_job(Mod, {Id, Type, Encode, Decode}) ->
    Enc = case Encode of
              none -> none;
              {value, Term} -> call(fun() -> encode(Mod, Type, Term) end)
          end,
    Dec = case Decode of
              none -> none;
              {bytes, Bytes} -> call(fun() -> decode(Mod, Type, Bytes) end)
          end,
    {Id, Enc, Dec}.

encode(Mod, Type, Term) ->
    try Mod:encode(Type, Term) of
        {ok, Bin} when is_binary(Bin) -> {ok, Bin};
        {ok, Other} -> {ok, iolist_to_binary(Other)};
        {error, Reason} -> {error, reason(Reason)};
        Other -> {error, fmt("unexpected result ~0P", [Other, 30])}
    catch
        Class:Reason:Stk -> {error, fmt("~p: ~0P at ~0P", [Class, Reason, 30, top(Stk), 10])}
    end.

decode(Mod, Type, Bytes) ->
    try Mod:decode(Type, Bytes) of
        {ok, Value} -> {ok, Value};
        {ok, Value, _Rest} -> {ok, Value};
        {error, Reason} -> {error, reason(Reason)};
        Other -> {error, fmt("unexpected result ~0P", [Other, 30])}
    catch
        Class:Reason:Stk -> {error, fmt("~p: ~0P at ~0P", [Class, Reason, 30, top(Stk), 10])}
    end.

%% Run Fun in a process of its own so that a runaway call cannot take the VM down.
call(Fun) ->
    Opts = [monitor, {max_heap_size, #{size => ?MAX_HEAP_WORDS, kill => true, error_logger => false}}],
    {Pid, Ref} = spawn_opt(fun() -> exit({result, Fun()}) end, Opts),
    receive
        {'DOWN', Ref, process, Pid, {result, Result}} -> Result;
        {'DOWN', Ref, process, Pid, killed} -> {error, <<"killed: heap limit exceeded">>};
        {'DOWN', Ref, process, Pid, Reason} -> {error, fmt("process died: ~0P", [Reason, 30])}
    after ?CALL_TIMEOUT ->
        exit(Pid, kill),
        receive {'DOWN', Ref, process, Pid, _} -> ok end,
        {error, <<"timeout">>}
    end.

%% The generated code reports {asn1, {Reason, Stacktrace}}: keep the reason and the
%% function that failed, drop the rest of the stack trace.
reason({asn1, {Reason, [{_, _, _, _} | _] = Stk}}) ->
    fmt("~0P in ~0P", [Reason, 30, top(Stk), 10]);
reason({asn1, Reason}) ->
    fmt("~0P", [Reason, 30]);
reason(Reason) ->
    fmt("~0P", [Reason, 30]).

top([{M, F, A, _} | _]) when is_list(A) -> {M, F, length(A)};
top([{M, F, A, _} | _]) -> {M, F, A};
top(_) -> unknown.

fmt(Format, Args) ->
    Bin = unicode:characters_to_binary(io_lib:format(Format, Args)),
    case Bin of
        <<Head:2000/binary, _/binary>> -> <<Head/binary, "...">>;
        _ -> Bin
    end.
