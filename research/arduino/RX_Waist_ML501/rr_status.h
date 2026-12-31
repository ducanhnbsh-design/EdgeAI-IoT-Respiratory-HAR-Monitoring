#pragma once
#include <stdint.h>
#include <string.h>
namespace rrstatus {
// The tagged reserved word preserves the 48-byte RR wire layout and SD records.
enum Code:uint8_t {UNKNOWN=0,OK,NEED_60S,MISSING_CSI,MISSING_ACC,MISSING_FILTER,
 LOW_VARIATION,BAD_FEATURES,TX_OFFLINE,CSI_STALE,UDP_STALE,RESULT_STALE,
 NO_SPECTRUM_ENERGY,LOAD_SHED,RESULT_ONLY};
inline const char *name(uint8_t code){
 switch(code){
 case OK:return "OK";case NEED_60S:return "CHUA_DU_60_GIAY";
 case MISSING_CSI:return "THIEU_MAU_CSI";case MISSING_ACC:return "THIEU_GIA_TOC";
 case MISSING_FILTER:return "THIEU_TIN_HIEU_SAU_KHOI_DONG";
 case LOW_VARIATION:return "IT_KENH_CO_BIEN_THIEN";case BAD_FEATURES:return "DAC_TRUNG_KHONG_HOP_LE";
 case TX_OFFLINE:return "MAT_KET_NOI_TX";case CSI_STALE:return "CSI_HIEN_TAI_QUA_CU";
 case UDP_STALE:return "UDP_HIEN_TAI_QUA_CU";case RESULT_STALE:return "KET_QUA_QUA_CU";
 case NO_SPECTRUM_ENERGY:return "PHO_CHUA_CO_NANG_LUONG";
 case LOAD_SHED:return "GIAM_TAI_CSI_YEU";case RESULT_ONLY:return "CHE_DO_RESULT_ONLY";
 default:return "RX_CHUA_GUI_LY_DO";
 }
}
inline uint8_t code(const char *reason){
 if(!reason)return UNKNOWN;
 if(!strcmp(reason,"ML_RR60_UOC_LUONG"))return OK;
 for(unsigned i=1;i<=RESULT_ONLY;++i)if(!strcmp(reason,name(i)))return uint8_t(i);
 return UNKNOWN;
}
inline uint16_t pack(const char *reason){return uint16_t(0xa500U|code(reason));}
inline const char *unpack(uint16_t word){return (word&0xff00U)==0xa500U?name(uint8_t(word)):name(UNKNOWN);}
}
