# Question quality report

Generated 2026-11-15 19:43 by `scripts/eval_questions.py`. LLM mode: **mock** (no Gemini key configured, so deterministic generation).

Paper pattern used: Part A 10 x 2 marks (target L1 Remember), Part B 6 x 5 marks (target L2 Understand), Part C 5 x 10 marks (target L3 Apply), 100 marks, three sets, generated through the real upload, confirm and generate API flow.

## CAI2502 Deep Learning

| Set | Questions | Marks | Modules | COs | Bloom (actual) | Banned stems | Avg words by marks | Length issues | Diagram | Numerical | Repeated stems |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Set A | 21 | 100 | 5/5 | 5/5 | L1:9, L2:9, L3:2, L4:1 | 0 | 2m:11.2, 5m:19.8, 10m:41.4 | 0 | 6 | 2 | 0 |
| Set B | 21 | 100 | 5/5 | 5/5 | L1:7, L2:11, L3:1, L4:2 | 0 | 2m:11.7, 5m:19.0, 10m:42.0 | 0 | 5 | 1 | 0 |
| Set C | 21 | 100 | 5/5 | 5/5 | L1:6, L2:11, L3:3, L4:1 | 0 | 2m:13.9, 5m:15.7, 10m:32.0 | 0 | 3 | 0 | 0 |

Near-duplicate pairs (similarity >= 0.85) within and across sets: **0**
Topics shared between sets: **32**

- **Set Equivalence** (warning): 3 set(s) compared on marks, question count, module coverage, CO spread, Bloom band spread (L1-L2, L3-L4, L5-L6) and difficulty: 1 difference(s). Topic overlap across sets: Set A/Set B: 9 shared topic(s); Set A/Set C: 11 shared topic(s); Set B/Set C: 12 shared topic(s).
  - Set C differs from Set A on bloom_band: {'L1-L2': 17, 'L3-L4': 4} vs {'L1-L2': 18, 'L3-L4': 3}
- **Bloom Distribution (L1-L6)** (passed): L1 Remember: target 48% / actual 43%; L2 Understand: target 29% / actual 43%; L3 Apply: target 24% / actual 10%; L4 Analyse: target 0% / actual 5%. Distribution difference 19%.

Questions matching generic patterns (to review): **1**
- Explain long short-term memory (LSTM) and gated recurrent units (GRUs) with a suitable example.

### Before and after (same confirmed syllabus)

| Generator | Questions sampled | Banned stems | Distinct 4-word stems | Most repeated stem |
|---|---|---|---|---|
| Old fallback templates | 30 | 15 | 10 | "list any four key" x5 |
| New engine | 63 | 0 | 61 | "what is the purpose" x2 |

### All generated questions

**Set A**

1. State the perceptron learning rule and name the role of the bias term.  _(2m, L1 Remember, CO1, Foundations of Deep Learning)_
2. What is a forward pass in a feedforward neural network?  _(2m, L1 Remember, CO1, Foundations of Deep Learning)_
3. What are the two learnable parameters in batch normalisation and what is their purpose?  _(2m, L1 Remember, CO2, Optimization, Regularization & Model Improvement)_
4. Name any three learning-rate scheduling strategies used in training deep networks.  _(2m, L1 Remember, CO2, Optimization, Regularization & Model Improvement)_
5. What is the purpose of a pooling layer in a convolutional neural network?  _(2m, L1 Remember, CO3, CNNs and Deep Learning for Vision)_
6. What is a skip (residual) connection in ResNet?  _(2m, L1 Remember, CO3, CNNs and Deep Learning for Vision)_
7. Name the three gates of an LSTM cell and state the function of the forget gate.  _(2m, L1 Remember, CO4, RNNs and Sequential Deep Learning Models)_
8. Why are recurrent neural networks suited to sequential data?  _(2m, L2 Understand, CO4, RNNs and Sequential Deep Learning Models)_
9. What is the bottleneck layer of an autoencoder?  _(2m, L1 Remember, CO5, Deep Unsupervised and Generative Models)_
10. What is the building block of a Deep Belief Network?  _(2m, L1 Remember, CO5, Deep Unsupervised and Generative Models)_
11. Explain the model of an artificial neuron with a labelled diagram and relate each part to a biological neuron.  _(5m, L2 Understand, CO1, Foundations of Deep Learning) [diagram]_
12. Sketch typical training and validation loss curves for an overfitting model and explain how they guide the choice of when to stop training.  _(5m, L2 Understand, CO2, Optimization, Regularization & Model Improvement) [diagram]_
13. Describe two real applications of CNN-based image classification and, for one of them, explain the data and evaluation metric you would use.  _(5m, L2 Understand, CO3, CNNs and Deep Learning for Vision)_
14. Explain how you would prepare a univariate time series (for example, daily electricity demand) for training an LSTM forecaster, including windowing and scaling.  _(5m, L2 Understand, CO4, RNNs and Sequential Deep Learning Models)_
15. Explain the structure of a Restricted Boltzmann Machine with a diagram and write its energy function.  _(5m, L2 Understand, CO5, Deep Unsupervised and Generative Models) [diagram]_
16. Explain the training algorithm of a Kohonen self-organising map, including the role of the neighbourhood function.  _(5m, L2 Understand, CO5, Deep Unsupervised and Generative Models) [diagram]_
17. Minimise L(w) = w^2 starting from w = 2.0 using gradient descent with momentum (learning rate 0.1, momentum coefficient 0.9, initial velocity 0). (a) Perform three iterations, tabulating the gradient, velocity and weight at each step. (6 marks) (b) Repeat the first three iterations without momentum and compare the progress towards the minimum. (4 marks)  _(10m, L3 Apply, CO1, Foundations of Deep Learning) [numerical]_
18. A parameter w = 0.5 is updated with the Adam optimiser (learning rate 0.1, beta1 = 0.9, beta2 = 0.999, epsilon = 1e-8). The gradients at the first two steps are 0.4 and -0.2. (a) Compute m, v, the bias-corrected estimates and the updated weight at each step. (7 marks) (b) Explain why the first update has magnitude close to the learning rate. (3 marks)  _(10m, L3 Apply, CO2, Optimization, Regularization & Model Improvement) [numerical]_
19. Explain the residual block of ResNet with a neat labelled diagram. Discuss how residual learning makes it possible to train networks with more than 100 layers.  _(10m, L2 Understand, CO3, CNNs and Deep Learning for Vision) [diagram]_
20. Explain the attention mechanism in an encoder-decoder model with a neat labelled diagram. Write the equations for the alignment scores, the attention weights and the context vector, and state how attention helps time-series prediction.  _(10m, L2 Understand, CO4, RNNs and Sequential Deep Learning Models) [diagram]_
21. Write the minimax objective of a GAN and explain how the generator and discriminator are trained alternately. Analyse two common training challenges and how they are addressed.  _(10m, L4 Analyse, CO5, Deep Unsupervised and Generative Models)_

**Set B**

1. Write the derivative of the sigmoid function in terms of its output.  _(2m, L1 Remember, CO1, Foundations of Deep Learning)_
2. Write the expression for binary cross-entropy loss for a single training example.  _(2m, L1 Remember, CO1, Foundations of Deep Learning)_
3. What is early stopping and which quantity is monitored to trigger it?  _(2m, L1 Remember, CO2, Optimization, Regularization & Model Improvement)_
4. List any four quantities you would monitor in TensorBoard while training a deep network.  _(2m, L1 Remember, CO2, Optimization, Regularization & Model Improvement)_
5. Define stride and padding in the context of a convolution layer.  _(2m, L1 Remember, CO3, CNNs and Deep Learning for Vision)_
6. Why does VGG stack several 3 x 3 convolutions instead of using one large filter?  _(2m, L2 Understand, CO3, CNNs and Deep Learning for Vision)_
7. Why is gradient clipping used when training recurrent neural networks?  _(2m, L2 Understand, CO4, RNNs and Sequential Deep Learning Models)_
8. What problem of the basic encoder-decoder model does the attention mechanism solve?  _(2m, L2 Understand, CO4, RNNs and Sequential Deep Learning Models)_
9. What is meant by associative memory in a Hopfield network?  _(2m, L1 Remember, CO5, Deep Unsupervised and Generative Models)_
10. What is the reparameterisation trick in a variational autoencoder?  _(2m, L1 Remember, CO5, Deep Unsupervised and Generative Models)_
11. Explain how the backpropagation algorithm computes the gradient of the loss with respect to a hidden-layer weight. Write the update rule for that weight.  _(5m, L2 Understand, CO1, Foundations of Deep Learning)_
12. Explain how dropout regularises a neural network. Draw the network before and after dropout is applied during one training step.  _(5m, L2 Understand, CO2, Optimization, Regularization & Model Improvement) [diagram]_
13. Describe two applications of image classification and, for one of them, state the input data and the output expected.  _(5m, L2 Understand, CO3, CNNs and Deep Learning for Vision)_
14. Explain long short-term memory (LSTM) and gated recurrent units (GRUs) with a suitable example.  _(5m, L2 Understand, CO4, RNNs and Sequential Deep Learning Models)_
15. Explain the architecture of a Generative Adversarial Network with a neat diagram, describing the roles of the generator and the discriminator.  _(5m, L2 Understand, CO5, Deep Unsupervised and Generative Models) [diagram]_
16. Explain how a Hopfield network stores and recalls patterns. Write the Hebbian weight rule it uses.  _(5m, L2 Understand, CO5, Deep Unsupervised and Generative Models) [diagram]_
17. A network has one input x, one hidden neuron and one output neuron, both with sigmoid activation and no bias. The weights are w1 = 0.3 (input to hidden) and w2 = -0.6 (hidden to output). For x = 0.5, target t = 0.0, squared-error loss E = 0.5 (t - y)^2 and learning rate 0.5, (a) perform the forward pass. (3 marks) (b) Use backpropagation to compute the error terms and the updated weights. (7 marks)  _(10m, L3 Apply, CO1, Foundations of Deep Learning) [numerical]_
18. Analyse how poor weight initialisation leads to vanishing or exploding activations in a deep network. Explain how Xavier and He initialisation keep the variance of activations stable across layers.  _(10m, L4 Analyse, CO2, Optimization, Regularization & Model Improvement)_
19. (a) Explain transfer learning and fine-tuning with pre-trained models (e.g., VGG, ResNet) with a neat labelled diagram. (5 marks) (b) Describe one application of transfer learning and fine-tuning with pre-trained models (e.g., VGG, ResNet), explaining each step involved. (5 marks)  _(10m, L2 Understand, CO3, CNNs and Deep Learning for Vision) [diagram]_
20. (a) Explain recurrent neural networks (RNNs) with a neat labelled diagram. (5 marks) (b) Describe one application of recurrent neural networks (RNNs), explaining each step involved. (5 marks)  _(10m, L2 Understand, CO4, RNNs and Sequential Deep Learning Models) [diagram]_
21. Analyse how the size of the bottleneck layer affects the reconstruction quality and the usefulness of the representation learned by an autoencoder. Compare undercomplete and overcomplete autoencoders and explain how regularisation makes the overcomplete case useful.  _(10m, L4 Analyse, CO5, Deep Unsupervised and Generative Models)_

**Set C**

1. What causes the vanishing gradient problem in deep networks?  _(2m, L2 Understand, CO1, Foundations of Deep Learning)_
2. List any four activation functions used in deep neural networks and give the output range of each.  _(2m, L1 Remember, CO1, Foundations of Deep Learning)_
3. Why should the weights of a neural network not all be initialised to zero?  _(2m, L2 Understand, CO2, Optimization, Regularization & Model Improvement)_
4. How does L1 regularisation differ from L2 regularisation in its effect on the learned weights?  _(2m, L2 Understand, CO2, Optimization, Regularization & Model Improvement)_
5. Write the formula for the spatial output size of a convolution layer in terms of input size, filter size, padding and stride.  _(2m, L1 Remember, CO3, CNNs and Deep Learning for Vision)_
6. Distinguish between feature extraction and fine-tuning in transfer learning.  _(2m, L2 Understand, CO3, CNNs and Deep Learning for Vision)_
7. List any two applications of time-series prediction.  _(2m, L1 Remember, CO4, RNNs and Sequential Deep Learning Models)_
8. What are long short-term memory (LSTM) and gated recurrent units (GRUs)? State one situation where they are used.  _(2m, L1 Remember, CO4, RNNs and Sequential Deep Learning Models)_
9. Define Kohonen self-organizing maps (SOMs) and state one situation where it is used.  _(2m, L1 Remember, CO5, Deep Unsupervised and Generative Models)_
10. What is the purpose of the KL-divergence term in the loss of a variational autoencoder?  _(2m, L1 Remember, CO5, Deep Unsupervised and Generative Models)_
11. Outline the steps involved in building a neural network from scratch using NumPy, explaining the purpose of each step.  _(5m, L2 Understand, CO1, Foundations of Deep Learning)_
12. Explain how early stopping and model checkpointing work together during training, and state the role of the patience parameter.  _(5m, L2 Understand, CO2, Optimization, Regularization & Model Improvement)_
13. Explain CNN architectures with reference to LeNet, AlexNet and VGG.  _(5m, L2 Understand, CO3, CNNs and Deep Learning for Vision)_
14. Explain the exploding gradient problem and describe two techniques used to control it during training.  _(5m, L2 Understand, CO4, RNNs and Sequential Deep Learning Models)_
15. Describe two applications of generative models and, for one of them, state the input data and the output expected.  _(5m, L2 Understand, CO5, Deep Unsupervised and Generative Models)_
16. Explain autoencoders with reference to vanilla autoencoders, denoising autoencoders and sparse autoencoders.  _(5m, L2 Understand, CO5, Deep Unsupervised and Generative Models)_
17. (a) Write the perceptron training algorithm and draw the model of a perceptron. (6 marks) (b) Explain, with a labelled diagram, why stacking perceptrons with non-linear activations makes an MLP a universal approximator. (4 marks)  _(10m, L3 Apply, CO1, Foundations of Deep Learning) [diagram]_
18. (a) Explain the key steps of overfitting vs. underfitting. (4 marks) (b) Apply overfitting vs. underfitting to a worked example of your own choosing, showing each step and interpreting the result. (6 marks)  _(10m, L3 Apply, CO2, Optimization, Regularization & Model Improvement)_
19. (a) Explain convolutional neural networks (CNNs) with a neat labelled diagram. (5 marks) (b) Describe one application of convolutional neural networks (CNNs), explaining each step involved. (5 marks)  _(10m, L2 Understand, CO3, CNNs and Deep Learning for Vision) [diagram]_
20. With a neat labelled diagram of an LSTM cell, explain the equations of its gates and cell-state update, and show how the cell state helps overcome the vanishing gradient problem.  _(10m, L3 Apply, CO4, RNNs and Sequential Deep Learning Models) [diagram]_
21. Compare GANs and variational autoencoders as generative models in terms of training objective, sample quality, structure of the latent space and training stability. For each, name one application where it is the better choice.  _(10m, L4 Analyse, CO5, Deep Unsupervised and Generative Models)_

## CAI3400 Image Processing and Analysis

| Set | Questions | Marks | Modules | COs | Bloom (actual) | Banned stems | Avg words by marks | Length issues | Diagram | Numerical | Repeated stems |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Set A | 21 | 100 | 5/5 | 5/5 | L1:10, L2:7, L3:3, L4:1 | 0 | 2m:12.0, 5m:17.7, 10m:45.8 | 0 | 4 | 2 | 0 |
| Set B | 21 | 100 | 5/5 | 5/5 | L1:8, L2:9, L3:2, L4:2 | 0 | 2m:13.3, 5m:19.2, 10m:37.4 | 0 | 4 | 1 | 0 |
| Set C | 21 | 100 | 5/5 | 5/5 | L1:5, L2:12, L3:1, L4:3 | 0 | 2m:10.0, 5m:19.2, 10m:33.4 | 0 | 3 | 0 | 0 |

Near-duplicate pairs (similarity >= 0.85) within and across sets: **0**
Topics shared between sets: **32**

- **Set Equivalence** (passed): 3 set(s) compared on marks, question count, module coverage, CO spread, Bloom band spread (L1-L2, L3-L4, L5-L6) and difficulty: all match. Topic overlap across sets: Set A/Set B: 11 shared topic(s); Set A/Set C: 11 shared topic(s); Set B/Set C: 10 shared topic(s).
- **Bloom Distribution (L1-L6)** (passed): L1 Remember: target 48% / actual 48%; L2 Understand: target 29% / actual 33%; L3 Apply: target 24% / actual 14%; L4 Analyse: target 0% / actual 5%. Distribution difference 10%.

Questions matching generic patterns (to review): **2**
- State two advantages of deep learning for image processing.
- Explain image acquisition, sampling, and quantization with a suitable example.

### Before and after (same confirmed syllabus)

| Generator | Questions sampled | Banned stems | Distinct 4-word stems | Most repeated stem |
|---|---|---|---|---|
| Old fallback templates | 30 | 15 | 16 | "explain the working principle" x5 |
| New engine | 63 | 0 | 62 | "a explain the key" x2 |

### All generated questions

**Set A**

1. Write the expression for the power-law (gamma) transformation and state the effect of gamma less than 1.  _(2m, L1 Remember, CO1, Introduction to Image Processing)_
2. Write the homogeneous transformation matrix for rotating an image by an angle theta about the origin.  _(2m, L1 Remember, CO1, Introduction to Image Processing)_
3. Write the formula for the spatial output size of a convolution layer in terms of input size, filter size, padding and stride.  _(2m, L1 Remember, CO2, Image Enhancement and Restoration)_
4. Name any four noise models used in image restoration.  _(2m, L1 Remember, CO2, Image Enhancement and Restoration)_
5. Write the 3x3 Sobel masks for detecting horizontal and vertical edges.  _(2m, L1 Remember, CO3, Image Compression and Representation for Analysis)_
6. What is a seed point in region growing segmentation?  _(2m, L1 Remember, CO3, Image Compression and Representation for Analysis)_
7. List any three texture features that can be derived from a GLCM.  _(2m, L1 Remember, CO4, Image Analysis and Applications)_
8. What is template matching in image analysis?  _(2m, L1 Remember, CO4, Image Analysis and Applications)_
9. What is a skip (residual) connection in ResNet?  _(2m, L1 Remember, CO5, AI-based Image Processing Techniques)_
10. What is Intersection over Union (IoU) in object detection?  _(2m, L1 Remember, CO5, AI-based Image Processing Techniques)_
11. With a neat diagram, explain how a continuous image is converted into a digital image through sampling and quantisation. State the effect of reducing each.  _(5m, L2 Understand, CO1, Introduction to Image Processing) [diagram]_
12. Explain the steps of filtering an image in the frequency domain using the 2-D discrete Fourier transform, with a block diagram.  _(5m, L2 Understand, CO2, Image Enhancement and Restoration) [diagram]_
13. Explain Otsu's method for selecting a global threshold, stating the quantity it maximises.  _(5m, L2 Understand, CO3, Image Compression and Representation for Analysis)_
14. Explain how colour histograms and colour moments are used as features for image retrieval.  _(5m, L2 Understand, CO4, Image Analysis and Applications)_
15. Describe two real applications of CNN-based image classification and, for one of them, explain the data and evaluation metric you would use.  _(5m, L2 Understand, CO5, AI-based Image Processing Techniques)_
16. Explain the encoder-decoder architecture of U-Net with a neat labelled diagram.  _(5m, L2 Understand, CO5, AI-based Image Processing Techniques) [diagram]_
17. A CNN takes a 64 x 64 x 3 input and applies: Conv1 with 8 filters of 3 x 3 (stride 1, padding 1), ReLU, 2 x 2 max pooling (stride 2), Conv2 with 16 filters of 3 x 3 (stride 1, padding 1), ReLU, 2 x 2 max pooling (stride 2), then a fully connected layer with 5 outputs. (a) Compute the output shape after every layer. (6 marks) (b) Compute the number of learnable parameters in each layer and in total. (4 marks)  _(10m, L3 Apply, CO1, Introduction to Image Processing) [numerical]_
18. A 3-bit image (44 pixels, grey levels 0 to 7) has the following histogram: r0=11, r1=1, r2=0, r3=4, r4=4, r5=3, r6=10, r7=11. Perform histogram equalisation: compute the PDF, CDF and the new grey level for each input level, and tabulate the equalised histogram.  _(10m, L3 Apply, CO2, Image Enhancement and Restoration) [numerical]_
19. (a) Explain the key steps of morphological operations. (4 marks) (b) Apply morphological operations to a worked example of your own choosing, showing each step and interpreting the result. (6 marks)  _(10m, L3 Apply, CO3, Image Compression and Representation for Analysis)_
20. Explain the residual block of ResNet with a neat labelled diagram. Discuss how residual learning makes it possible to train networks with more than 100 layers.  _(10m, L2 Understand, CO4, Image Analysis and Applications) [diagram]_
21. (a) Compare a classical image-processing pipeline (hand-crafted features with a classifier) with an end-to-end CNN for image classification in terms of accuracy, data needs, compute and interpretability. (6 marks) (b) Explain how transfer learning reduces the data needed by the CNN approach. (4 marks)  _(10m, L4 Analyse, CO5, AI-based Image Processing Techniques)_

**Set B**

1. Distinguish between spatial resolution and intensity (grey-level) resolution of a digital image.  _(2m, L2 Understand, CO1, Introduction to Image Processing)_
2. What are intensity transformation functions and histogram operations? State one situation where they are used.  _(2m, L1 Remember, CO1, Introduction to Image Processing)_
3. What is the bottleneck layer of an autoencoder?  _(2m, L1 Remember, CO2, Image Enhancement and Restoration)_
4. Write the 3 x 3 averaging (box) filter mask and state its effect on an image.  _(2m, L1 Remember, CO2, Image Enhancement and Restoration)_
5. List any four shape descriptors that can be computed from a binary object.  _(2m, L1 Remember, CO3, Image Compression and Representation for Analysis)_
6. What is the purpose of the skip connections in U-Net?  _(2m, L1 Remember, CO3, Image Compression and Representation for Analysis)_
7. Give one example of an image-analysis or learning task in each of biomedical imaging, satellite image analysis and industrial automation.  _(2m, L1 Remember, CO4, Image Analysis and Applications)_
8. Give one example each of a colour, a texture and a shape feature used to describe an image region.  _(2m, L2 Understand, CO4, Image Analysis and Applications)_
9. State two advantages of deep learning for image processing.  _(2m, L1 Remember, CO5, AI-based Image Processing Techniques)_
10. State the role of GANs (Generative adversarial networks) in image generation.  _(2m, L1 Remember, CO5, AI-based Image Processing Techniques)_
11. Explain image acquisition, sampling, and quantization with a suitable example.  _(5m, L2 Understand, CO1, Introduction to Image Processing)_
12. Explain the image degradation and restoration model with a block diagram and write its equation in the spatial and frequency domains.  _(5m, L2 Understand, CO2, Image Enhancement and Restoration) [diagram]_
13. Explain erosion and dilation of a binary image with a 3x3 structuring element. Illustrate each with a small example drawn on a grid.  _(5m, L2 Understand, CO3, Image Compression and Representation for Analysis) [diagram]_
14. Explain how an object can be recognised by matching local keypoint descriptors between a template and a scene image, including how false matches are rejected.  _(5m, L2 Understand, CO4, Image Analysis and Applications)_
15. Outline the steps to fine-tune a pre-trained CNN on a small image dataset using PyTorch or TensorFlow, naming the main functions or classes you would use.  _(5m, L2 Understand, CO5, AI-based Image Processing Techniques)_
16. Explain CNN architectures with reference to VGG, ResNet and MobileNet.  _(5m, L2 Understand, CO5, AI-based Image Processing Techniques)_
17. (a) Write the homogeneous transformation matrices for translation, scaling and rotation of a 2-D image. (6 marks) (b) Derive the single composite matrix that rotates an image by 30 degrees about the point (50, 50). (4 marks)  _(10m, L4 Analyse, CO1, Introduction to Image Processing)_
18. The 5 x 5 image region below contains salt-and-pepper noise: [20 10 16 10 16; 16 15 15 10 14; 15 16 255 15 10; 10 12 255 255 12; 16 15 12 18 10]. (a) Apply a 3 x 3 median filter to the nine interior pixels and write the filtered 3 x 3 result. (6 marks) (b) Compute the 3 x 3 mean filter output at the centre pixel and explain why the median filter performs better here. (4 marks)  _(10m, L3 Apply, CO2, Image Enhancement and Restoration) [numerical]_
19. Write the region splitting and merging algorithm using a quadtree. Illustrate it on a small image of your choice with a labelled quadtree diagram.  _(10m, L3 Apply, CO3, Image Compression and Representation for Analysis) [diagram]_
20. Explain how YOLO performs object detection, with a diagram of the grid-based prediction. Describe the role of non-maximum suppression.  _(10m, L2 Understand, CO4, Image Analysis and Applications) [diagram]_
21. Analyse the underlying assumptions of AI-based super-resolution (ESRGAN, RealSR), the situations in which these assumptions fail, and how such failures can be detected and reduced.  _(10m, L4 Analyse, CO5, AI-based Image Processing Techniques)_

**Set C**

1. Distinguish between 4-connectivity and 8-connectivity of pixels.  _(2m, L2 Understand, CO1, Introduction to Image Processing)_
2. Define CNN-based representations vs. classical transforms and state one situation where it is used.  _(2m, L1 Remember, CO1, Introduction to Image Processing)_
3. Why does direct inverse filtering amplify noise?  _(2m, L2 Understand, CO2, Image Enhancement and Restoration)_
4. What is residual learning in DnCNN?  _(2m, L1 Remember, CO2, Image Enhancement and Restoration)_
5. What is hysteresis thresholding in the Canny edge detector?  _(2m, L1 Remember, CO3, Image Compression and Representation for Analysis)_
6. Distinguish between global and adaptive thresholding.  _(2m, L2 Understand, CO3, Image Compression and Representation for Analysis)_
7. What are OpenCV-based projects and datasets for image analysis? State one situation where they are used.  _(2m, L1 Remember, CO4, Image Analysis and Applications)_
8. Define feature extraction and state one situation where it is used.  _(2m, L1 Remember, CO4, Image Analysis and Applications)_
9. Distinguish between feature extraction and fine-tuning in transfer learning.  _(2m, L2 Understand, CO5, AI-based Image Processing Techniques)_
10. Why does VGG stack several 3 x 3 convolutions instead of using one large filter?  _(2m, L2 Understand, CO5, AI-based Image Processing Techniques)_
11. Explain histogram equalisation and state why the output histogram is only approximately uniform for digital images.  _(5m, L2 Understand, CO1, Introduction to Image Processing)_
12. Explain image sharpening using the Laplacian. Write the 3x3 Laplacian mask and the expression for the sharpened image.  _(5m, L2 Understand, CO2, Image Enhancement and Restoration)_
13. Explain connected-component labelling of a binary image and how it is used to count and measure objects.  _(5m, L2 Understand, CO3, Image Compression and Representation for Analysis)_
14. Describe an image-analysis pipeline for one of the following: detecting defects on a production line, or measuring vegetation cover from satellite images. Identify each processing stage.  _(5m, L2 Understand, CO4, Image Analysis and Applications)_
15. Explain the architecture of a Generative Adversarial Network with a neat diagram, describing the roles of the generator and the discriminator.  _(5m, L2 Understand, CO5, AI-based Image Processing Techniques) [diagram]_
16. Explain how pretrained networks is used for image classification, with a block diagram of the main steps.  _(5m, L2 Understand, CO5, AI-based Image Processing Techniques) [diagram]_
17. Analyse the effect on image quality of (i) reducing spatial resolution while keeping 256 grey levels and (ii) reducing grey levels while keeping the spatial resolution. Describe the artefacts produced in each case and the minimum values acceptable for a medical image.  _(10m, L4 Analyse, CO1, Introduction to Image Processing)_
18. Compare ideal, Butterworth and Gaussian low-pass filters in the frequency domain. Sketch their transfer functions and explain which one avoids ringing and why.  _(10m, L4 Analyse, CO2, Image Enhancement and Restoration) [diagram]_
19. (a) Explain the key steps of comparative study: AI vs classical segmentation. (4 marks) (b) Apply comparative study: AI vs classical segmentation to a worked example of your own choosing, showing each step and interpreting the result. (6 marks)  _(10m, L3 Apply, CO3, Image Compression and Representation for Analysis)_
20. (a) Explain texture analysis using statistical and structural methods. (5 marks) (b) Describe one application of texture analysis using statistical and structural methods, explaining each step involved. (5 marks)  _(10m, L2 Understand, CO4, Image Analysis and Applications)_
21. Compare GANs and variational autoencoders as generative models in terms of training objective, sample quality, structure of the latent space and training stability. For each, name one application where it is the better choice.  _(10m, L4 Analyse, CO5, AI-based Image Processing Techniques)_

## Manual review (15 questions read, Deep Learning Set C, 2 and 5 marks)

13 of 15 read as examiner-written and syllabus-specific. Two were generic and were fixed before this run:
- "Define long short-term memory (LSTM) and gated recurrent units (GRUs) and state one situation where it is used." now reads "What are ... ? State one situation where they are used."
- "Explain convolutional neural networks (CNNs) with reference to convolution, pooling, filters." now joins the list with "and".
LLM mode for this report: mock (no Gemini key). The live Gemini path is covered by `tests/test_live_llm_path.py` with a fake client (valid JSON used, malformed JSON falls back).

## Faculty style comparison

No sample faculty papers were supplied (`tests/fixtures/faculty_papers/` is empty), so style agreement could not be measured. Listed under Needs from client.

## Result

All hard checks passed (marks fit, no banned stems, generation succeeded).
