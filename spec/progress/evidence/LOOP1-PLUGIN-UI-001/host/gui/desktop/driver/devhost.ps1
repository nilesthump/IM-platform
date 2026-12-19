# Loopback-only, private test worker. The existing ASP.NET localhost development
# certificate stays in its provider. The upstream uses the temporary Caddy CA.
param([Parameter(Mandatory)][int]$Port,[Parameter(Mandatory)][string]$Authority,[Parameter(Mandatory)][int]$Listen)
$ErrorActionPreference = 'Stop'
if ($Port -lt 1024 -or $Port -gt 65535 -or $Port -eq $Listen -or $Listen -eq 8443 -or $Listen -lt 1024 -or $Listen -gt 65535) {throw 'Unexpected port'}
$trusted = @(Get-ChildItem Cert:/CurrentUser/Root | Where-Object Subject -eq 'CN=localhost')
$available = @(Get-ChildItem Cert:/CurrentUser/My | Where-Object {
    $_.Subject -eq 'CN=localhost' -and $_.HasPrivateKey -and $_.Thumbprint -in $trusted.Thumbprint -and
    $_.NotAfter -gt [datetime]::Now -and $_.NotBefore -le [datetime]::Now -and
    $_.Extensions.Oid.Value -contains '1.3.6.1.4.1.311.84.1.1' -and $_.Verify()
})
if($available.Count -ne 1){throw 'A single trusted local development certificate is required'}
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using System.IO;
using System.Net;
using System.Net.Security;
using System.Net.Sockets;
using System.Security.Cryptography.X509Certificates;
public class LoopbackChat {
    static async Task Bridge(TcpClient downstream,int port,X509Certificate2 target,X509Certificate2 root) {
        using var client=downstream;
        using var local=new SslStream(client.GetStream());
        using var remote=new TcpClient();
        using var timeout=new CancellationTokenSource(TimeSpan.FromSeconds(12));
        await local.AuthenticateAsServerAsync(new SslServerAuthenticationOptions{
            ServerCertificate=target,ClientCertificateRequired=false
        }, timeout.Token);
        if(!String.Equals(local.TargetHostName, "localhost", StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Unexpected server name");
        await remote.ConnectAsync(IPAddress.Loopback, port, timeout.Token);
        using var server=new SslStream(remote.GetStream());
        var chain = new X509ChainPolicy {
            TrustMode=X509ChainTrustMode.CustomRootTrust, RevocationMode=X509RevocationMode.NoCheck,
            DisableCertificateDownloads=true
        };
        chain.CustomTrustStore.Add(root);
        await server.AuthenticateAsClientAsync(new SslClientAuthenticationOptions{
            TargetHost="localhost", CertificateChainPolicy=chain
        },timeout.Token);
        using var stop = new CancellationTokenSource();
        var read=local.CopyToAsync(server,stop.Token);
        var write=server.CopyToAsync(local,stop.Token);
        var completed=await Task.WhenAny(read,write);
        await stop.CancelAsync();
        foreach(var copy in new[]{read,write}) {
            try {await copy;}
            catch(OperationCanceledException e) when(copy!=completed && e.CancellationToken==stop.Token) {}
            catch(IOException e) when(e.InnerException is SocketException sock &&
                (sock.SocketErrorCode==SocketError.ConnectionReset || sock.SocketErrorCode==SocketError.ConnectionAborted)) {
                // Closing a test WebSocket or exiting the client can reset a TCP leg.
                // Report this observation; the caller separately requires application-level success.
                Console.WriteLine("Socket closed: "+sock.SocketErrorCode);
            }
        }
    }
    public static async Task Run(int port,int listen,X509Certificate2 cert, string pem) {
        using var root=X509Certificate2.CreateFromPem(pem);
        var listener=new TcpListener(IPAddress.Loopback,listen);
        listener.ExclusiveAddressUse=true;
        var connections=new List<Task>();
        using var stop=new CancellationTokenSource();
        listener.Start();
        Console.WriteLine("READY "+Convert.ToBase64String(cert.RawData));
        var signal=Task.Run(()=>Console.ReadLine());
        try {
            while(true) {
                var connection=listener.AcceptTcpClientAsync(stop.Token).AsTask();
                if(await Task.WhenAny(connection,signal)==signal) {
                    await stop.CancelAsync();
                    try {(await connection).Dispose();}
                    catch(OperationCanceledException e) when(e.CancellationToken==stop.Token) {}
                    if(await signal!="STOP") throw new IOException("Lost worker control channel");
                    break;
                }
                connections.Add(Bridge(await connection,port,cert,root));
            }
        } finally {
            listener.Stop();
        }
        await Task.WhenAll(connections).WaitAsync(TimeSpan.FromSeconds(20));
        Console.WriteLine("Closed "+connections.Count+" loopback connections");
    }
}
'@
$ca=Get-Content -LiteralPath $Authority -Raw -Encoding ascii
[LoopbackChat]::Run($Port,$Listen,$available[0],$ca).GetAwaiter().GetResult()
