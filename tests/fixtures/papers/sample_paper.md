# Attention Is All You Need: A Summary

## Abstract

We propose a new simple network architecture, the Transformer, based solely on attention mechanisms. The dominant sequence transduction models are based on complex recurrent or convolutional neural networks.

## Introduction

Recurrent neural networks have been firmly established as state of the art approaches in sequence modeling. However, they suffer from limitations related to sequential computation and long-range dependencies.

The Transformer architecture addresses these limitations by relying entirely on self-attention to draw global dependencies between input and output.

## Methodology

The Transformer follows an encoder-decoder structure using stacked self-attention and point-wise fully connected layers. Multi-head attention allows the model to attend to information from different representation subspaces.

## Results

The Transformer achieves state-of-the-art results on English-to-German and English-to-French translation tasks while requiring significantly less training time.

## Conclusion

The Transformer is the first transduction model relying entirely on self-attention. It can be trained significantly faster than architectures based on recurrent or convolutional layers.
