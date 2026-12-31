"""Quảng bá Mi Band: giữ nguồn thời gian nhận; không giả thời gian đo."""
import time
from datetime import datetime,timezone,timedelta
from .codec import utc

def advertisement_value(adv):
    for uid,data in adv.service_data.items():
        if '180d' in uid.lower() and len(data)>=2:
            return data[1],'SERVICE_DATA_180D_UNVERIFIED'
    for company,data in adv.manufacturer_data.items():
        if len(data)==24 and data[:3]==bytes([2,2,1]):
            return data[3],f'MANUFACTURER_{company}_UNVERIFIED'
    return None,None

class Band:
    def __init__(self,cfg,session):
        self.cfg=cfg;self.session=session;self.seq=0;self.last=float('-inf')

    def packet(self,device,adv,wall_ms=None,mono=None):
        if device.address.lower()!=self.cfg['mac'].lower():return None
        if not self.cfg['allow_legacy_advertisement_decoder']:return None
        now=time.monotonic() if mono is None else mono
        if now-self.last<self.cfg['min_publish_interval_s']:return None
        bpm,method=advertisement_value(adv)
        if bpm is None:return None
        ms=int(time.time()*1000) if wall_ms is None else wall_ms
        # Kể cả giá trị nghi vấn vẫn được ghi/gửi, nhưng valid=false.
        valid=40<=bpm<=220 and bpm not in self.cfg['suspect_values']
        self.seq+=1;self.last=now
        local=datetime.fromtimestamp(ms/1000,timezone(timedelta(hours=7)))
        return dict(schema='heart_rate.v2',device_id=self.cfg['device_id'],session_id=self.session,
            seq=self.seq,heart_rate=bpm,unit='bpm',timestamp=ms//1000,timestamp_ms=ms,
            received_at_utc=utc(ms),received_at_local=local.isoformat(timespec='milliseconds'),
            time_basis='BLE_RECEIVE_PC',measurement_timestamp_ms=None,measurement_freshness='UNKNOWN',
            source='MIBAND5_BLE_ADVERTISEMENT',decode_method=method,
            decode_status='VERIFIED_BY_USER' if self.cfg['decoder_validated_by_user'] else 'UNVERIFIED',
            valid=valid,quality_reasons=[] if valid else ['GIA_TRI_NGHI_VAN_CAN_DOI_CHIEU'])
