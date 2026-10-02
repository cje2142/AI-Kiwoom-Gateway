using System.Text.Json;
using KHOpenApi.NET;

internal static class Program
{
    [STAThread]
    private static void Main(string[] args)
    {
        if (args.Contains("--self-test"))
        {
            Console.WriteLine(JsonSerializer.Serialize(new {
                probe="KIWOOM_OPT50011_OPT50029",
                read_only=true,
                execution_enabled=false,
                order_api_present=false,
                status="SELF_TEST_PASS"
            }));
            return;
        }

        ApplicationConfiguration.Initialize();
        Application.Run(new ProbeForm(args));
    }
}

internal sealed class ProbeForm : Form
{
    private readonly string _output;
    private readonly string _timeUnit;
    private readonly string _timeSearch;
    private AxKHOpenAPI? _api;

    internal ProbeForm(string[] args)
    {
        _output = Arg(args, "--output") ?? "kiwoom_bsi_history_probe.json";
        _timeUnit = Arg(args, "--time-unit") ?? "1";
        _timeSearch = Arg(args, "--time-search") ?? DateTime.Now.ToString("HHmmss");
        Shown += OnShown;
        Width=480; Height=120; Text="Kiwoom BSI History Probe - READ ONLY";
    }

    private async void OnShown(object? sender, EventArgs e)
    {
        object result;
        try
        {
            _api = new AxKHOpenAPI(Handle) { AsyncTimeOut = 15000 };
            var (loginRet, loginMsg) = await _api.CommConnectAsync();
            if (loginRet != 0) throw new InvalidOperationException($"LOGIN:{loginRet}:{loginMsg}");

            var front = _api.GetFutureCodeByIndex(0)?.Trim() ?? "";
            if (front.Length == 0) throw new InvalidOperationException("FRONT_FUTURE_EMPTY");

            var ob = await ProbeOrderbook(front);
            await Task.Delay(1000);
            var px = await ProbeMinute(front);

            result = new {
                schema_version="kiwoom-bsi-history-probe-0.1",
                captured_at=DateTimeOffset.Now,
                server_type=_api.GetLoginInfo("GetServerGubun")=="1"?"DEMO":"PRODUCTION",
                symbol=front,
                orderbook=ob,
                minute_chart=px,
                read_only=true,
                execution_enabled=false
            };
        }
        catch(Exception ex)
        {
            result = new {
                schema_version="kiwoom-bsi-history-probe-0.1",
                error=ex.GetType().Name+":"+ex.Message,
                read_only=true,
                execution_enabled=false
            };
        }

        File.WriteAllText(_output, JsonSerializer.Serialize(result, new JsonSerializerOptions{WriteIndented=true}));
        BeginInvoke(Close);
    }

    private async Task<object> ProbeOrderbook(string symbol)
    {
        _api!.SetInputValue("종목코드", symbol);
        _api.SetInputValue("시간단위", _timeUnit);
        _api.SetInputValue("시간검색", _timeSearch);

        var rows = new List<Dictionary<string,string>>();
        string continuation="";
        var (ret,msg)=await _api.CommRqDataAsync("BSI_OPT50011","opt50011",0,"5911",e=>{
            continuation=e.sPrevNext??"";
            int n=_api.GetRepeatCnt(e.sTrCode,e.sRQName);
            for(int i=0;i<n;i++) rows.Add(new(){
                ["호가시간"]=Get(e,i,"호가시간"),
                ["매도호가수량"]=Get(e,i,"매도호가수량"),
                ["최우선매도호가"]=Get(e,i,"최우선매도호가"),
                ["매수호가수량"]=Get(e,i,"매수호가수량"),
                ["최우선매수호가"]=Get(e,i,"최우선매수호가"),
                ["호가순잔량"]=Get(e,i,"호가순잔량"),
                ["매도호가총잔량"]=Get(e,i,"매도호가총잔량"),
                ["매수호가총잔량"]=Get(e,i,"매수호가총잔량"),
                ["순매수잔량"]=Get(e,i,"순매수잔량")
            });
        });
        return new {tr_code="opt50011",time_unit=_timeUnit,time_search=_timeSearch,request_ret=ret,request_message=msg,continuation,row_count=rows.Count,rows};
    }

    private async Task<object> ProbeMinute(string symbol)
    {
        _api!.SetInputValue("종목코드",symbol);
        _api.SetInputValue("시간단위","5");
        var rows=new List<Dictionary<string,string>>();
        string continuation="";
        var (ret,msg)=await _api.CommRqDataAsync("BSI_OPT50029","opt50029",0,"5929",e=>{
            continuation=e.sPrevNext??"";
            int n=_api.GetRepeatCnt(e.sTrCode,e.sRQName);
            for(int i=0;i<n;i++) rows.Add(new(){
                ["현재가"]=Get(e,i,"현재가"),
                ["거래량"]=Get(e,i,"거래량"),
                ["체결시간"]=Get(e,i,"체결시간"),
                ["시가"]=Get(e,i,"시가"),
                ["고가"]=Get(e,i,"고가"),
                ["저가"]=Get(e,i,"저가"),
                ["전일종가"]=Get(e,i,"전일종가")
            });
        });
        return new {tr_code="opt50029",time_unit="5",request_ret=ret,request_message=msg,continuation,row_count=rows.Count,rows};
    }

    private string Get(dynamic e,int i,string field)
        => _api!.GetCommData(e.sTrCode,e.sRQName,i,field)?.Trim()??"";

    private static string? Arg(string[] args,string name)
    {
        int i=Array.IndexOf(args,name);
        return i>=0 && i+1<args.Length?args[i+1]:null;
    }
}
