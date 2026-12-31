#pragma once
#include <cmath>
#include <cstring>
#include <algorithm>
// Đặc trưng Mean
float findMean(float *myArray, long size_arr) {
  float sum = 0.0;
  for (int i = 0; i < size_arr; i++) {
    sum += myArray[i];
  }
  float mean = sum / size_arr;
  return mean;
}

// Đặc trưng SD
float findSD(float *myArray, long size_arr) {
  float mean = findMean(myArray, size_arr);
  float sumSquaredDiff = 0.0;
  for (int i = 0; i < size_arr; i++) {
    float diff = myArray[i] - mean;
    sumSquaredDiff += diff * diff;
  }
  float sd = sqrt(sumSquaredDiff / size_arr);  // hoặc chia cho (size_arr - 1) nếu bạn muốn SD theo mẫu
  return sd;
}

// Đặc trưng RMS
float findRMS(float *myArray, long size_arr) {
  float sumSquares = 0.0;
  for (int i = 0; i < size_arr; i++) {
    sumSquares += myArray[i] * myArray[i];
  }
  float rms = sqrt(sumSquares / size_arr);
  return rms;
}

// Đặc trưng Maximum
float findMax(float *myArray, long size_arr) {
  float maxVal = myArray[0];
  for (long i = 1; i < size_arr; i++) {
    if (myArray[i] > maxVal)
      maxVal = myArray[i];
  }
  return maxVal;
}

// Đặc trưng Minimum
float findMin(float *myArray, long size_arr) {
  float minVal = myArray[0];
  for (long i = 1; i < size_arr; i++) {
    if (myArray[i] < minVal) {
      minVal = myArray[i];
    }
  }
  return minVal;
}

// Đặc trưng Range
float findRange(float *myArray, long size_arr) {
  float maxVal = findMax(myArray, size_arr);
  float minVal = findMin(myArray, size_arr);
  float range = maxVal - minVal;
  return range;
}

// Đặc trưng Median
float findMedian(float *myArray, long size_arr) {
  // Sao chép mảng để không phá hủy mảng gốc
  float temp[50];
  memcpy(temp, myArray, sizeof(float) * size_arr);
  // Sắp xếp tăng dần
  std::sort(temp, temp+size_arr);
  float median = 0.0;
  if (size_arr % 2 == 0) {
    // Nếu số phần tử chẵn: lấy trung bình 2 phần tử giữa
    int mid = size_arr / 2;
    median = (temp[mid - 1] + temp[mid]) / 2.0;
  } else {
    // Nếu lẻ: lấy phần tử chính giữa
    int mid = size_arr / 2;
    median = temp[mid];
  }
  return median;
}

// Đặc trưng IQR
float findIqr(float *myArray, long size_arr, int var_q3, int var_q1) {
  // Sao chép mảng để không phá hủy mảng gốc
  float temp[50];
  memcpy(temp, myArray, sizeof(float) * size_arr);
  // Sắp xếp mảng theo thứ tự tăng dần
  std::sort(temp, temp+size_arr);
  // Tính chỉ số Q1 và Q3 (dùng float để hỗ trợ nội suy nếu cần)
  float pos_q1 = (var_q1 / 100.0) * (size_arr - 1);
  float pos_q3 = (var_q3 / 100.0) * (size_arr - 1);
  // Tính Q1
  int idx_q1 = floor(pos_q1);
  float frac_q1 = pos_q1 - idx_q1;
  float q1 = temp[idx_q1];
  if (frac_q1 > 0 && idx_q1 + 1 < size_arr) {
    q1 += frac_q1 * (temp[idx_q1 + 1] - temp[idx_q1]);  // Nội suy tuyến tính
  }
  // Tính Q3
  int idx_q3 = floor(pos_q3);
  float frac_q3 = pos_q3 - idx_q3;
  float q3 = temp[idx_q3];
  if (frac_q3 > 0 && idx_q3 + 1 < size_arr) {
    q3 += frac_q3 * (temp[idx_q3 + 1] - temp[idx_q3]);
  }
  float iqr = q3 - q1;
  return iqr;
}

static void harFeatures(const float samples[50][3],float f[24]) {
  float axis[50];
  for(int a=0;a<3;++a){
    for(int i=0;i<50;++i)axis[i]=samples[i][a];
    f[a]=findMean(axis,50);f[3+a]=findSD(axis,50);f[6+a]=findRMS(axis,50);
    f[9+a]=findMax(axis,50);f[12+a]=findMin(axis,50);f[15+a]=findRange(axis,50);
    f[18+a]=findMedian(axis,50);f[21+a]=findIqr(axis,50,75,25);
  }
}
