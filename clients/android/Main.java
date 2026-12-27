package de.butchies.gezeiten;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.hardware.biometrics.*;
import android.os.*;
import android.net.Uri;
import android.graphics.Color;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.io.*;
import java.net.URI;

public class Main extends Activity {
 private byte[] exportBytes;
 private WebView web;
 private class Exports {
  @JavascriptInterface public void save(String name,String mime,String base64){
   if(base64.length()>22000000 || !name.matches("[A-Za-z0-9._-]{1,80}") ||
      !(mime.startsWith("text/csv")||mime.startsWith("text/calendar")||mime.equals("image/jpeg")))return;
   runOnUiThread(()->{
    if(!foreground||!unlocked||exportBytes!=null)return;
    try{exportBytes=android.util.Base64.decode(base64,android.util.Base64.DEFAULT);
     Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(mime.split(";")[0]).putExtra(Intent.EXTRA_TITLE,name);
     startActivityForResult(i,8);
    }catch(Exception e){exportBytes=null;}
   });
  }
 }
 protected void onActivityResult(int request,int result,Intent intent){
  super.onActivityResult(request,result,intent);
  if(request==9){
   ValueCallback<Uri[]> cb=fileCb;fileCb=null;if(cb==null)return;
   Uri u=(result==RESULT_OK&&intent!=null)?intent.getData():null;
   cb.onReceiveValue(u!=null?new Uri[]{u}:null);return;
  }
  if(request!=8)return;
  try{if(result==RESULT_OK&&intent!=null&&exportBytes!=null)try(OutputStream out=getContentResolver().openOutputStream(intent.getData())){out.write(exportBytes);}}
  catch(IOException e){Toast.makeText(this,"Speichern fehlgeschlagen",Toast.LENGTH_LONG).show();}
  finally{exportBytes=null;}
 }

 private LinearLayout gate;
 private CancellationSignal signal;
 private String origin;
 private boolean unlocked,foreground;
 private PermissionRequest pendingCamera;
 private ValueCallback<Uri[]> fileCb;
 private static final int STRONG=BiometricManager.Authenticators.BIOMETRIC_STRONG;
 public void onCreate(Bundle state){
  super.onCreate(state); getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
  final String defaultServer="https://butchies-groove.duckdns.org:8931";
  origin=getPreferences(0).getString("server",defaultServer);
  if("https://finanzen.home.arpa:8443".equalsIgnoreCase(origin)){
   origin=defaultServer;
   getPreferences(0).edit().putString("server",origin).apply();
  }
  gate=new LinearLayout(this);gate.setGravity(Gravity.CENTER);gate.setOrientation(1);gate.setPadding(42,40,42,40);gate.setBackgroundColor(Color.rgb(8,40,57));
 }
 protected void onStart(){super.onStart();foreground=true;lockScreen();}
 protected void onStop(){foreground=false;unlocked=false;if(signal!=null)signal.cancel();if(web!=null){setContentView(gate);web.destroy();web=null;}super.onStop();}
 private TextView text(String value,int size){TextView t=new TextView(this);t.setText(value);t.setTextSize(size);t.setTextColor(Color.WHITE);gate.addView(t);return t;}
 private Button button(String name,Runnable action){Button b=new Button(this);b.setText(name);gate.addView(b);b.setOnClickListener(v->action.run());return b;}
 private void lockScreen(){
  setContentView(gate);gate.removeAllViews();TextView logo=text("≈",66);text("Gezeiten",30);
  logo.setAlpha(0f);logo.setTranslationY(36);logo.animate().alpha(1).translationY(0).setDuration(550).start();
  boolean available=getSystemService(BiometricManager.class).canAuthenticate(STRONG)==BiometricManager.BIOMETRIC_SUCCESS;
  if(available){Button go=button("Mit Biometrie öffnen",()->authenticate());go.postDelayed(()->{if(foreground&&!unlocked&&go.isShown())authenticate();},600);}
  else{text("Starke Gerätebiometrie in Android einrichten, um Gezeiten zu öffnen.",16);button("Android-Einstellungen",()->startActivity(new Intent(android.provider.Settings.ACTION_SECURITY_SETTINGS)));}
 }
 private void authenticate(){
  if(!foreground||unlocked||(signal!=null&&!signal.isCanceled()))return;
  signal=new CancellationSignal();
  new BiometricPrompt.Builder(this).setTitle("Gezeiten entsperren").setAllowedAuthenticators(STRONG)
   .setNegativeButton("Abbrechen",getMainExecutor(),(d,w)->signal=null).build()
   .authenticate(signal,getMainExecutor(),new BiometricPrompt.AuthenticationCallback(){
    public void onAuthenticationError(int code,CharSequence msg){signal=null;}
    public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult result){signal=null;if(foreground){unlocked=true;open();}}
   });
 }
 private void settings(){
  EditText field=new EditText(this);field.setSingleLine();field.setText(origin);
  new AlertDialog.Builder(this).setTitle("HTTPS-Serveradresse").setView(field).setNegativeButton("Abbrechen",null)
  .setPositiveButton("Speichern",(d,w)->{try{
   URI u=new URI(field.getText().toString().trim());
   if(!"https".equals(u.getScheme())||u.getHost()==null||u.getUserInfo()!=null||u.getQuery()!=null||u.getFragment()!=null||!(u.getPath().isEmpty()||u.getPath().equals("/")))throw new Exception();
   origin="https://"+u.getRawAuthority();getPreferences(0).edit().putString("server",origin).apply();web.loadUrl(origin+"/");
  }catch(Exception e){Toast.makeText(this,"Gültige HTTPS-Adresse eingeben",Toast.LENGTH_LONG).show();}}).show();
 }
 private boolean same(Uri u){return origin.equals(u.getScheme()+"://"+u.getEncodedAuthority());}
 private WebResourceResponse deny(){return new WebResourceResponse("text/plain","utf-8",403,"Forbidden",null,new ByteArrayInputStream(new byte[0]));}
 private void open(){
  LinearLayout root=new LinearLayout(this);root.setOrientation(1);root.setPadding(0,0,0,0);setContentView(root);
  root.setOnApplyWindowInsetsListener((v,i)->{android.graphics.Insets edges=i.getInsets(WindowInsets.Type.systemBars());v.setPadding(edges.left,edges.top,edges.right,edges.bottom);return i;});
  Button config=new Button(this);config.setText("Server · "+Uri.parse(origin).getHost());config.setOnClickListener(v->settings());root.addView(config);
  web=new WebView(this);root.addView(web,new LinearLayout.LayoutParams(-1,0,1));WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setCacheMode(WebSettings.LOAD_NO_CACHE);
  web.addJavascriptInterface(new Exports(),"GezeitenExport");
  web.setWebViewClient(new WebViewClient(){
   public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){Uri uri=r.getUrl();
    if(r.isForMainFrame() && ("https://banking.postbank.de/".equals(uri.toString())||"https://www.paypal.com/reports/dlog".equals(uri.toString()))){
      try{startActivity(new Intent(Intent.ACTION_VIEW,uri));}catch(ActivityNotFoundException e){Toast.makeText(Main.this,"Kein Browser verfügbar",Toast.LENGTH_LONG).show();}return true;
    }
    return !same(r.getUrl())||!"/".equals(r.getUrl().getPath());}
   public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest r){
    Uri u=r.getUrl();if(!same(u))return deny();String path=u.getPath();
    if(path.startsWith("/api/")&&!r.isForMainFrame())return null;
    if(path.equals("/"))path="/index.html";else if(!path.matches("/assets/[a-zA-Z0-9._-]+"))return deny();
    try{return new WebResourceResponse(path.endsWith(".js")?"application/javascript":path.endsWith(".css")?"text/css":"text/html","utf-8",getAssets().open(path.substring(1)));}
    catch(IOException e){return deny();}
   }
  });
  web.setWebChromeClient(new WebChromeClient(){
   public void onPermissionRequest(PermissionRequest r){
    if(!unlocked||!same(r.getOrigin())||!java.util.Arrays.asList(r.getResources()).contains(PermissionRequest.RESOURCE_VIDEO_CAPTURE)){r.deny();return;}
    if(checkSelfPermission(android.Manifest.permission.CAMERA)==PackageManager.PERMISSION_GRANTED)r.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
    else{pendingCamera=r;requestPermissions(new String[]{android.Manifest.permission.CAMERA},7);}
   }
   public void onPermissionRequestCanceled(PermissionRequest r){if(pendingCamera==r)pendingCamera=null;}
   /* 2.2.1: Dateiauswahl (CSV-Import bei Postbank/PayPal) – ohne diese Methode passiert beim Tippen auf „Datei auswählen“ nichts */
   public boolean onShowFileChooser(WebView v,ValueCallback<Uri[]> cb,FileChooserParams p){
    if(!unlocked||!foreground){cb.onReceiveValue(null);return true;}
    if(fileCb!=null)fileCb.onReceiveValue(null);
    fileCb=cb;
    try{
     Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
      .putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"text/csv","text/comma-separated-values","text/plain","application/csv","application/vnd.ms-excel","application/octet-stream"});
     startActivityForResult(i,9);
    }catch(Exception e){fileCb=null;cb.onReceiveValue(null);Toast.makeText(Main.this,"Dateiauswahl nicht verfügbar",Toast.LENGTH_LONG).show();}
    return true;
   }
  });
  web.loadUrl(origin+"/");
 }
 public void onRequestPermissionsResult(int code,String[] perms,int[] results){super.onRequestPermissionsResult(code,perms,results);if(code==7&&pendingCamera!=null){if(unlocked&&results.length>0&&results[0]==0)pendingCamera.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});else pendingCamera.deny();pendingCamera=null;}}
}
