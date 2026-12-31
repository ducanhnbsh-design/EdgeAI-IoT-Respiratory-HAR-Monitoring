#ifndef FEATURES_H
#define FEATURES_H

void extractFeatures(float* x, float* y, float* z, float* features, int size);
float findMean(float *arr, long n);
float findSD(float *arr, long n);
float findRMS(float *arr, long n);
float findMax(float *arr, long n);
float findMin(float *arr, long n);
float findRange(float *arr, long n);
float findMedian(float *arr, long n);
float findIQR(float *arr, long n, int q3, int q1);

#endif // FEATURES_H
