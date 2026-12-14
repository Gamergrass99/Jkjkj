// SPDX-License-Identifier: MIT
#include <bluefruit.h>
#include <Adafruit_TinyUSB.h>
#include <Wire.h>
#include <Adafruit_LittleFS.h>
#include <InternalFileSystem.h>
using namespace Adafruit_LittleFS_Namespace;
BLEHidAdafruit mouse;
const uint8_t svcID[]={0x11,0x58,0x0a,0x16,0xca,0x89,0xed,0xb2,0x94,0x4a,0x52,0x35,0x00,0x00,0xba,0xab};
const uint8_t charID[]={0x11,0x58,0x0a,0x16,0xca,0x89,0xed,0xb2,0x94,0x4a,0x52,0x35,0x01,0x00,0xba,0xab};
BLEService motion(svcID);
BLECharacteristic raw(charID);
struct Profile {
  uint32_t magic=0x41423101;
  float gain=9, dead=1.5;
  int16_t center[5][4]={};
  uint8_t valid=0;
} cfg;
int16_t m[6],pressure[4];
int train=-1, samples=0, candidate=0, repeats=0, gesture=0;
long sums[4];
float bias[3]={}, dx=0,dy=0,wheel=0;
int cal=0, lastButton=-1;
uint32_t lastActive,lastSample,lastReport;
bool sleeping=false,stream=false;
bool wr(uint8_t r,uint8_t v){
  Wire1.beginTransmission(0x6a); Wire1.write(r); Wire1.write(v);
  return Wire1.endTransmission()==0;
}
bool rd(uint8_t r,void *out,uint8_t n){
  Wire1.beginTransmission(0x6a);Wire1.write(r);
  if(Wire1.endTransmission(false)||Wire1.requestFrom((uint8_t)0x6a,n)!=n)return false;
  return Wire1.readBytes((char*)out,n)==n;
}
void resetMotion(){
  dx=dy=wheel=0; gesture=candidate=repeats=0;lastButton=-1;
}
void active(){
  digitalWrite(4,HIGH);
  while(!(wr(0x12,0x44)&&wr(0x10,0x60)&&wr(0x11,0x64)))delay(100);
  delay(80); resetMotion(); sleeping=false;
  lastActive=millis();lastSample=lastReport=micros();
}
void setup(){
  digitalWrite(VBAT_ENABLE,LOW);pinMode(PIN_CHARGING_CURRENT,INPUT);
  pinMode(PIN_PDM_PWR,OUTPUT); digitalWrite(PIN_PDM_PWR,LOW);
  pinMode(4,OUTPUT); digitalWrite(4,LOW);
  Serial.begin(115200);analogReadResolution(12);analogSampleTime(10);
  InternalFS.begin();File f(InternalFS);
  if(f.open("/air",FILE_O_READ)){
    Profile p;
    if(f.read((uint8_t*)&p,sizeof p)==sizeof p && p.magic==cfg.magic &&
       p.gain>=1 && p.gain<=40 && p.dead>=0 && p.dead<=10) cfg=p;
    f.close();
  }
  pinMode(PIN_LSM6DS3TR_C_POWER,OUTPUT);digitalWrite(PIN_LSM6DS3TR_C_POWER,HIGH);
  delay(50);Wire1.begin();Wire1.setClock(400000);
  uint8_t id;
  while(!rd(15,&id,1)||id!=0x6a){Serial.println("IMU ID failure");delay(500);}
  Bluefruit.begin();Bluefruit.autoConnLed(false);Bluefruit.setName("AirBand");
  Bluefruit.Periph.setConnInterval(6,8);
  mouse.begin();motion.begin();raw.setProperties(CHR_PROPS_NOTIFY);
  raw.setPermission(SECMODE_ENC_NO_MITM,SECMODE_NO_ACCESS);raw.setFixedLen(16);raw.begin();
  Bluefruit.Advertising.addFlags(BLE_GAP_ADV_FLAGS_LE_ONLY_GENERAL_DISC_MODE);
  Bluefruit.Advertising.addAppearance(BLE_APPEARANCE_HID_MOUSE);
  Bluefruit.Advertising.addService(mouse);Bluefruit.ScanResponse.addName();
  Bluefruit.Advertising.restartOnDisconnect(true);Bluefruit.Advertising.start(0);active();
}
void command(){
  int c=Serial.read();lastActive=millis();
  if(c>='0'&&c<='4'){
    train=c-'0';samples=0;memset(sums,0,sizeof sums);resetMotion();
  }
  if(c=='s'){
    File f(InternalFS);
    if(f.open("/air",FILE_O_WRITE)){
      f.seek(0);bool ok=f.write((uint8_t*)&cfg,sizeof cfg)==sizeof cfg;
      f.close();Serial.println(ok?"Saved":"Write failed");
    }else Serial.println("Open failed");
  }
  if(c=='r'){stream=!stream;resetMotion();}
  if(c=='c'){cal=0;resetMotion();}
  if(c=='+')cfg.gain=min(40.f,cfg.gain+1);
  if(c=='-')cfg.gain=max(1.f,cfg.gain-1);
  if(c=='[')cfg.dead=max(0.f,cfg.dead-.25f);
  if(c==']')cfg.dead=min(10.f,cfg.dead+.25f);
  if(c=='?'){
    Serial.printf("gain %.1f dead %.2f trained %u cal %d raw %d\n",cfg.gain,cfg.dead,cfg.valid,cal,stream);
    for(int v:pressure){Serial.print(v);Serial.print(' ');} Serial.println();
  }
}
int classify(){
  if(train>=0){
    for(int i=0;i<4;i++)sums[i]+=pressure[i];
    if(++samples==100){
      for(int i=0;i<4;i++)cfg.center[train][i]=sums[i]/100;
      cfg.valid|=1<<train;train=-1;Serial.println("Captured");
    }return 0;
  }
  if(cfg.valid!=31)return 0;
  long best=100000000,second=best;int k=0;
  for(int j=0;j<5;j++){
    long dist=0;
    for(int i=0;i<4;i++){long d=pressure[i]-cfg.center[j][i];dist+=d*d;}
    if(dist<best){second=best;best=dist;k=j;}else if(dist<second)second=dist;
  }
  return best<640000 && best+10000<second?k:0;
}
float zone(float v){return copysignf(max(0.f,fabsf(v)-cfg.dead),v);}
void loop(){
  if(Serial.available()){command();if(sleeping)active();}
  if(sleeping){
    delay(40);int16_t a[3];
    if(!rd(0x28,a,6)){active();return;}
    for(int i=0;i<3;i++)if(abs(a[i]-m[i+3])>1700){active();break;}
    return;
  }
  uint32_t now=micros();
  if(now-lastSample<1300){delay(1);return;}
  if(now-lastSample<2280)return;
  uint8_t st;
  if(!rd(0x1e,&st,1) || (st&3)!=3 || !rd(0x22,m,12)){
    if(now-lastSample>30000){
      if(Bluefruit.connected())mouse.mouseReport(0,0,0);
      resetMotion();delay(5);
    }return;
  }
  float dt=min(.01f,(now-lastSample)*1e-6f);lastSample=now;
  if(cal<250){
    float g2=0;
    for(int i=0;i<3;i++)g2+=sq(m[i+3]/16384.f);
    if(g2<.9f||g2>1.1f||abs(m[0])>250||abs(m[1])>250||abs(m[2])>250){cal=0;return;}
    for(int i=0;i<3;i++)bias[i]+=(m[i]-bias[i])/(cal+1);
    cal++;return;
  }
  float x=-zone((m[2]-bias[2])*.0175f),y=zone((m[0]-bias[0])*.0175f);
  if(x||y||fabsf(m[1]-bias[1])>180)lastActive=millis();
  if(gesture==4)wheel+=y*dt*.25f;
  else {dx+=x*dt*cfg.gain;dy+=y*dt*cfg.gain;}
  if(now-lastReport<7000)return;
  lastReport=now;
  for(int i=0;i<4;i++)pressure[i]=analogRead(i);
  int k=classify();
  if(k!=candidate){candidate=k;repeats=1;}
  else if(repeats<3 && ++repeats==3){gesture=k;wheel=0;}
  if(gesture||train>=0||stream)lastActive=millis();
  if(!Bluefruit.connected())resetMotion();
  else if(stream){
    if(lastButton!=0 && mouse.mouseReport(0,0,0))lastButton=0;uint8_t msg[16];memcpy(msg,&now,4);memcpy(msg+4,m,12);
    raw.notify(msg,16);dx=dy=wheel=0;
  }else{
    int btn=gesture==2?2:(gesture==1||gesture==3);
    int u=constrain(dx,-127,127),v=constrain(dy,-127,127),w=constrain(wheel,-127,127);
    if((btn!=lastButton||u||v||w)&&mouse.mouseReport((uint8_t)btn,(int8_t)u,(int8_t)v,(int8_t)w)){
      lastButton=btn;dx-=u;dy-=v;wheel-=w;
    }
  }
  if(millis()-lastActive>60000 && lastButton<=0){
    digitalWrite(4,LOW);sleeping=true;wr(0x11,0);wr(0x10,0x20);
  }
}
