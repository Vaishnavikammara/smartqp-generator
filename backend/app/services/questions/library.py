"""
Examiner-written question patterns for Deep Learning and Image Processing.

Each entry is matched to a confirmed syllabus topic by keywords. Questions are
written the way an experienced examiner sets them: marks-aware, specific to the
concept, answerable in the time the marks allow, and free of generic stems.
They are original examples written for SmartQP (no faculty papers were supplied).

Tuple format: (marks_band, kind, diagram_required, text, answer_points)
marks_band: 2 (short), 5 (medium, 4 to 7 marks), 10 (long, 8 marks and above)
"""
from typing import List, Dict, Any

LIBRARY: List[Dict[str, Any]] = [
    # ------------------------------------------------------------ Deep learning
    {"keys": [r"perceptron", r"multi-?layer", r"\bmlp"], "q": [
        (2, "definition", False, "State the perceptron learning rule and name the role of the bias term.",
         ["w <- w + eta (t - y) x", "bias shifts the decision boundary away from the origin"]),
        (2, "explanation", False, "Why can a single-layer perceptron not solve the XOR problem?",
         ["XOR is not linearly separable", "a single perceptron forms one linear boundary"]),
        (5, "explanation", True, "With a neat labelled diagram, explain the architecture of a multi-layer perceptron and show how a hidden layer allows it to learn the XOR function.",
         ["input, hidden and output layers", "weighted sum and activation", "hidden units create non-linear decision regions", "XOR truth table mapping"]),
        (5, "comparison", False, "Differentiate between a single-layer perceptron and a multi-layer perceptron with respect to decision boundaries, training algorithm and the class of problems each can solve.",
         ["linear vs non-linear boundaries", "perceptron rule vs backpropagation", "linearly separable vs general problems"]),
        (10, "algorithm", True, "(a) Write the perceptron training algorithm and draw the model of a perceptron. (6 marks) (b) Explain, with a labelled diagram, why stacking perceptrons with non-linear activations makes an MLP a universal approximator. (4 marks)",
         ["initialise weights", "compute output and error", "update rule and convergence", "universal approximation intuition"]),
    ]},
    {"keys": [r"feed-?forward", r"forward pass"], "q": [
        (2, "definition", False, "What is a forward pass in a feedforward neural network?",
         ["inputs propagated layer by layer", "weighted sums and activations produce the output"]),
        (5, "explanation", True, "Explain the structure of a feedforward neural network with one hidden layer and write the equations for the forward pass using matrix notation.",
         ["h = f(W1 x + b1)", "y = g(W2 h + b2)", "labelled layer diagram"]),
        (10, "application", False, "A feedforward network has 4 inputs, one hidden layer of 5 neurons and 3 output neurons. (a) Calculate the total number of trainable parameters. (4 marks) (b) Write the forward-pass equations with matrix dimensions and explain how a softmax output layer turns the outputs into class probabilities. (6 marks)",
         ["4x5 + 5 = 25", "5x3 + 3 = 18", "total 43", "softmax normalisation"]),
    ]},
    {"keys": [r"activation function", r"\bsigmoid\b", r"\btanh\b", r"\brelu\b"], "q": [
        (2, "listing", False, "List any four activation functions used in deep neural networks and give the output range of each.",
         ["sigmoid (0,1)", "tanh (-1,1)", "ReLU [0,inf)", "Leaky ReLU (-inf,inf)"]),
        (2, "explanation", False, "What is the dying ReLU problem? Name one activation function that addresses it.",
         ["neurons output zero for all inputs and stop learning", "Leaky ReLU or ELU"]),
        (5, "comparison", False, "Compare the Sigmoid, Tanh and ReLU activation functions in terms of output range, gradient behaviour and computational cost. Which one would you choose for the hidden layers of a deep network, and why?",
         ["ranges", "saturation and vanishing gradients", "ReLU cheap and non-saturating for x>0", "choice justified"]),
        (10, "analysis", True, "(a) Sketch the Sigmoid, Tanh, ReLU and Leaky ReLU functions and their derivatives on labelled axes. (6 marks) (b) Using the derivatives, analyse why deep networks with sigmoid hidden units train slowly. (4 marks)",
         ["four curves and derivatives", "sigmoid derivative at most 0.25", "product of small gradients across layers"]),
    ]},
    {"keys": [r"loss function", r"cross-?entropy", r"\bmse\b"], "q": [
        (2, "definition", False, "Write the expression for binary cross-entropy loss for a single training example.",
         ["L = -[y log p + (1 - y) log(1 - p)]"]),
        (5, "comparison", False, "Differentiate between mean squared error and cross-entropy loss. Explain why cross-entropy is preferred for classification with a softmax output.",
         ["MSE for regression", "cross-entropy for probabilities", "stronger gradients with softmax", "probabilistic interpretation"]),
    ]},
    {"keys": [r"gradient descent", r"\bsgd\b", r"momentum"], "q": [
        (2, "comparison", False, "Distinguish between batch gradient descent and stochastic gradient descent.",
         ["full dataset vs one sample per update", "stable but slow vs noisy but fast"]),
        (5, "explanation", True, "Explain gradient descent with momentum. Use a contour sketch of the loss surface to show how momentum reduces oscillation compared with plain SGD.",
         ["v = beta v + grad", "w = w - eta v", "dampens oscillation across steep directions", "contour sketch"]),
        (10, "comparison", False, "(a) Compare batch, mini-batch and stochastic gradient descent in terms of convergence behaviour, memory use and suitability for large datasets. (6 marks) (b) Explain how the learning rate affects convergence, with the help of a sketch of loss against iterations. (4 marks)",
         ["three variants compared", "mini-batch as compromise", "too small slow, too large diverges"]),
    ]},
    {"keys": [r"backpropagation", r"back-?prop"], "q": [
        (2, "definition", False, "State the chain rule as it is used in backpropagation.",
         ["dL/dw = dL/dy . dy/dz . dz/dw"]),
        (5, "explanation", False, "Explain how the backpropagation algorithm computes the gradient of the loss with respect to a hidden-layer weight. Write the update rule for that weight.",
         ["output error", "error propagated using weights and activation derivative", "w = w - eta dL/dw"]),
        (10, "derivation", True, "For a network with one hidden layer, sigmoid activations and squared-error loss, derive the weight-update equations for the output layer and the hidden layer using backpropagation. Draw the network and mark the quantities used.",
         ["delta_out = (y - t) y (1 - y)", "delta_hidden = h (1 - h) sum(w delta_out)", "update rules", "labelled network"]),
    ]},
    {"keys": [r"vanishing", r"exploding"], "q": [
        (2, "explanation", False, "What causes the vanishing gradient problem in deep networks?",
         ["repeated multiplication of small derivatives", "early layers learn very slowly"]),
        (5, "explanation", False, "Explain the exploding gradient problem and describe two techniques used to control it during training.",
         ["large repeated products", "gradient clipping", "careful initialisation or normalisation"]),
        (10, "analysis", False, "Analyse why both vanishing and exploding gradients occur in deep feedforward and recurrent networks. Explain how ReLU activations, careful weight initialisation, batch normalisation and residual connections each reduce the problem.",
         ["product of Jacobians", "recurrent unrolling", "four remedies explained"]),
    ]},
    {"keys": [r"numpy", r"from scratch"], "q": [
        (5, "algorithm", False, "Write the steps (or NumPy-style pseudocode) to train a two-layer neural network from scratch, covering initialisation, forward pass, loss, backward pass and parameter update.",
         ["random init", "forward with matrix products", "loss", "gradients", "update loop"]),
        (10, "design", False, "Design a NumPy implementation of a two-layer network for binary classification. Write the functions for the forward pass, loss and backward pass, and explain how you would verify the gradients numerically.",
         ["function decomposition", "vectorised operations", "gradient check with finite differences"]),
    ]},
    {"keys": [r"weight initiali[sz]ation", r"\bxavier\b", r"\bhe\b initiali"], "q": [
        (2, "explanation", False, "Why should the weights of a neural network not all be initialised to zero?",
         ["symmetry: all neurons learn the same features", "no diversity in gradients"]),
        (5, "comparison", False, "Differentiate between Xavier (Glorot) and He initialisation. State the variance each uses and the activation function each is suited to.",
         ["Xavier var = 2/(n_in + n_out)", "He var = 2/n_in", "tanh/sigmoid vs ReLU"]),
        (10, "analysis", False, "Analyse how poor weight initialisation leads to vanishing or exploding activations in a deep network. Explain how Xavier and He initialisation keep the variance of activations stable across layers.",
         ["variance propagation", "too small shrinks, too large grows", "scaling by fan-in"]),
    ]},
    {"keys": [r"overfitting", r"underfitting", r"bias-?variance"], "q": [
        (2, "comparison", False, "Distinguish between overfitting and underfitting in terms of training and validation error.",
         ["overfitting: low train, high validation", "underfitting: high both"]),
        (5, "explanation", True, "Sketch typical training and validation loss curves for an overfitting model and explain how they guide the choice of when to stop training.",
         ["diverging curves", "validation minimum", "early stopping point"]),
        (10, "evaluation", False, "A CNN reaches 99% training accuracy but only 72% validation accuracy. Diagnose the problem and evaluate at least four remedies you would try, justifying the order in which you would apply them.",
         ["overfitting diagnosed", "data augmentation", "dropout or L2", "smaller model", "early stopping", "justified order"]),
    ]},
    {"keys": [r"regulari[sz]ation", r"\bdropout\b", r"\bl1\b", r"\bl2\b"], "q": [
        (2, "comparison", False, "How does L1 regularisation differ from L2 regularisation in its effect on the learned weights?",
         ["L1 drives weights to zero (sparsity)", "L2 shrinks weights smoothly"]),
        (2, "explanation", False, "Why is dropout switched off at inference time?",
         ["use full network for deterministic output", "activations are scaled to match training expectation"]),
        (5, "explanation", True, "Explain how dropout regularises a neural network. Draw the network before and after dropout is applied during one training step.",
         ["random deactivation with probability p", "prevents co-adaptation", "ensemble view", "scaling"]),
        (10, "comparison", False, "(a) Compare L1, L2 and dropout regularisation in terms of mechanism, effect on weights and typical use. (6 marks) (b) Write the modified loss function for L2 regularisation and show its effect on the gradient-descent update. (4 marks)",
         ["three methods compared", "L = L0 + lambda/2 sum w^2", "weight decay term in update"]),
    ]},
    {"keys": [r"batch normali[sz]ation"], "q": [
        (2, "definition", False, "What are the two learnable parameters in batch normalisation and what is their purpose?",
         ["gamma (scale) and beta (shift)", "restore representational power"]),
        (5, "explanation", False, "Explain the batch normalisation transform applied to a mini-batch and state two benefits it brings to training.",
         ["mean and variance of batch", "normalise, then scale and shift", "higher learning rates", "less sensitivity to initialisation"]),
        (10, "analysis", False, "Analyse how batch normalisation behaves differently during training and inference. Explain the role of running averages and discuss the problems that arise with very small batch sizes.",
         ["batch statistics vs running statistics", "moving average update", "noisy estimates with small batches"]),
    ]},
    {"keys": [r"optimi[sz]er", r"\badam\b", r"rmsprop", r"adagrad"], "q": [
        (2, "explanation", False, "What problem with AdaGrad does RMSprop address?",
         ["AdaGrad learning rate decays to near zero", "RMSprop uses an exponential moving average of squared gradients"]),
        (5, "comparison", False, "Compare AdaGrad, RMSprop and Adam in terms of how each adapts the learning rate for individual parameters.",
         ["accumulated squared gradients", "moving average of squared gradients", "first and second moments with bias correction"]),
        (10, "derivation", False, "Write the complete update equations of the Adam optimiser, including bias correction, and explain the role of each hyperparameter. Discuss why Adam often converges faster than plain SGD.",
         ["m and v updates", "bias-corrected m_hat and v_hat", "beta1, beta2, epsilon, eta", "adaptive per-parameter steps"]),
    ]},
    {"keys": [r"learning rate schedul", r"learning rate decay"], "q": [
        (2, "listing", False, "Name any three learning-rate scheduling strategies used in training deep networks.",
         ["step decay", "exponential decay", "cosine annealing or reduce-on-plateau"]),
        (5, "explanation", True, "Explain step decay and cosine annealing learning-rate schedules, sketching the learning rate against epochs for each.",
         ["piecewise constant drops", "smooth cosine curve", "sketches"]),
    ]},
    {"keys": [r"early stopping", r"checkpoint"], "q": [
        (2, "definition", False, "What is early stopping and which quantity is monitored to trigger it?",
         ["stop when validation loss stops improving", "patience"]),
        (5, "explanation", False, "Explain how early stopping and model checkpointing work together during training, and state the role of the patience parameter.",
         ["monitor validation metric", "save best weights", "patience delays stop", "restore best model"]),
    ]},
    {"keys": [r"tensorboard", r"diagnostic"], "q": [
        (2, "listing", False, "List any four quantities you would monitor in TensorBoard while training a deep network.",
         ["training and validation loss", "accuracy", "learning rate", "weight or gradient histograms"]),
        (5, "application", False, "Explain how TensorBoard can be used to detect overfitting and unstable training. Describe what you would look for in the scalar and histogram dashboards.",
         ["loss curves diverging", "exploding or vanishing weight histograms", "learning-rate effects"]),
    ]},
    {"keys": [r"convolution", r"\bcnn", r"pooling", r"\bfilters?\b", r"stride", r"padding"], "q": [
        (2, "explanation", False, "What is the purpose of a pooling layer in a convolutional neural network?",
         ["reduces spatial size", "adds translation invariance and lowers computation"]),
        (2, "definition", False, "Define stride and padding in the context of a convolution layer.",
         ["stride: step of the filter", "padding: border added to the input"]),
        (5, "explanation", True, "With a neat labelled diagram, explain the typical layer sequence of a CNN for image classification, from the input image to the softmax output.",
         ["convolution", "activation", "pooling", "flatten and fully connected", "softmax"]),
        (10, "comparison", True, "(a) Explain how parameter sharing and local connectivity make convolution layers more efficient than fully connected layers for images. (5 marks) (b) Compare max pooling and average pooling with a worked 4x4 example of your own. (5 marks)",
         ["shared kernel weights", "receptive field", "parameter count comparison", "pooling example"]),
    ]},
    {"keys": [r"lenet", r"alexnet", r"\bvgg", r"resnet", r"cnn architecture", r"mobilenet"], "q": [
        (2, "explanation", False, "What is a skip (residual) connection in ResNet?",
         ["adds the block input to its output", "eases gradient flow"]),
        (5, "comparison", False, "Compare AlexNet and VGG-16 with respect to filter sizes, depth and number of parameters.",
         ["11x11 and 5x5 vs stacked 3x3", "8 vs 16 layers", "about 60M vs 138M parameters"]),
        (10, "explanation", True, "Explain the residual block of ResNet with a neat labelled diagram. Discuss how residual learning makes it possible to train networks with more than 100 layers.",
         ["F(x) + x", "identity shortcut", "degradation problem", "gradient flow"]),
    ]},
    {"keys": [r"transfer learning", r"fine-?tun", r"pre-?trained", r"pretrained"], "q": [
        (2, "comparison", False, "Distinguish between feature extraction and fine-tuning in transfer learning.",
         ["freeze base and train new head", "unfreeze some layers and retrain with small learning rate"]),
        (5, "application", False, "You have only 2,000 labelled chest X-ray images. Explain how you would use a model pre-trained on ImageNet to build a classifier, stating which layers you would freeze and why.",
         ["load pretrained backbone", "replace classifier head", "freeze early layers", "fine-tune top layers with low learning rate", "augmentation"]),
        (10, "design", False, "Design a transfer-learning pipeline to classify images of five plant diseases using a pre-trained ResNet. Describe data preparation, model modification, the training schedule for feature extraction and fine-tuning, and how you would evaluate the model.",
         ["data split and augmentation", "new head with 5 outputs", "two-phase training", "metrics such as accuracy and confusion matrix"]),
    ]},
    {"keys": [r"image classification", r"use cases? in image"], "q": [
        (5, "application", False, "Describe two real applications of CNN-based image classification and, for one of them, explain the data and evaluation metric you would use.",
         ["two applications", "dataset description", "suitable metric"]),
    ]},
    {"keys": [r"recurrent", r"\brnn"], "q": [
        (2, "explanation", False, "Why are recurrent neural networks suited to sequential data?",
         ["hidden state carries information across time steps", "shared weights across time"]),
        (5, "explanation", True, "Draw an RNN unrolled over three time steps and write the equations for its hidden state and output.",
         ["h_t = tanh(W_hh h_{t-1} + W_xh x_t + b)", "y_t = W_hy h_t", "unrolled diagram"]),
        (10, "analysis", True, "Explain backpropagation through time for a simple RNN with a labelled unrolled diagram. Analyse why RNNs struggle to learn long-term dependencies.",
         ["unrolling", "gradients summed over time", "repeated multiplication by W_hh", "vanishing gradients"]),
    ]},
    {"keys": [r"\blstm", r"\bgru", r"long short-?term", r"gated recurrent"], "q": [
        (2, "listing", False, "Name the three gates of an LSTM cell and state the function of the forget gate.",
         ["input, forget and output gates", "forget gate decides what to discard from the cell state"]),
        (5, "comparison", False, "Differentiate between an LSTM cell and a GRU cell in terms of gates, memory state and number of parameters.",
         ["3 gates vs 2", "separate cell state vs merged", "GRU lighter"]),
        (10, "explanation", True, "With a neat labelled diagram of an LSTM cell, explain the equations of its gates and cell-state update, and show how the cell state helps overcome the vanishing gradient problem.",
         ["gate equations", "c_t = f_t * c_{t-1} + i_t * c~_t", "additive path for gradients"]),
    ]},
    {"keys": [r"attention"], "q": [
        (2, "explanation", False, "What problem of the basic encoder-decoder model does the attention mechanism solve?",
         ["fixed-length context bottleneck", "decoder can focus on relevant inputs"]),
        (5, "explanation", True, "Explain the attention mechanism in a sequence-to-sequence model. Show how the context vector is computed from the alignment scores.",
         ["scores between decoder state and encoder states", "softmax weights", "weighted sum context vector"]),
    ]},
    {"keys": [r"time-?series", r"sequential .*prediction"], "q": [
        (5, "application", False, "Explain how you would prepare a univariate time series (for example, daily electricity demand) for training an LSTM forecaster, including windowing and scaling.",
         ["sliding windows", "train and test split by time", "normalisation", "target definition"]),
        (10, "design", False, "Design an LSTM-based model to forecast next-day air quality from the previous 30 days of sensor readings. Specify the input shape, architecture, loss function and evaluation method.",
         ["input (30, features)", "LSTM layers and dense output", "MSE or MAE", "time-based validation"]),
    ]},
    {"keys": [r"autoencoder", r"denoising", r"\bsparse\b"], "q": [
        (2, "definition", False, "What is the bottleneck layer of an autoencoder?",
         ["low-dimensional latent code", "forces compressed representation"]),
        (5, "comparison", False, "Differentiate between a vanilla autoencoder, a denoising autoencoder and a sparse autoencoder.",
         ["reconstruction of input", "reconstruct clean from corrupted input", "sparsity penalty on activations"]),
        (10, "explanation", True, "Explain the architecture and training objective of a denoising autoencoder with a neat diagram. Describe how it can be used to remove noise from images.",
         ["encoder, bottleneck, decoder", "corrupted input, clean target", "reconstruction loss", "image denoising use"]),
    ]},
    {"keys": [r"boltzmann", r"\brbm"], "q": [
        (2, "explanation", False, "Why is a Restricted Boltzmann Machine called restricted?",
         ["no connections within a layer", "bipartite visible-hidden graph"]),
        (5, "explanation", True, "Explain the structure of a Restricted Boltzmann Machine with a diagram and write its energy function.",
         ["visible and hidden layers", "E(v,h) = -a.v - b.h - v.W.h"]),
    ]},
    {"keys": [r"deep belief", r"\bdbn"], "q": [
        (5, "explanation", False, "Explain greedy layer-wise pre-training of a Deep Belief Network.",
         ["stack of RBMs", "train one layer at a time", "fine-tune whole network"]),
    ]},
    {"keys": [r"self-?organi[sz]ing", r"kohonen", r"\bsom"], "q": [
        (2, "definition", False, "What is the best matching unit (BMU) in a Kohonen self-organising map?",
         ["neuron whose weight vector is closest to the input"]),
        (5, "algorithm", True, "Explain the training algorithm of a Kohonen self-organising map, including the role of the neighbourhood function.",
         ["find BMU", "update BMU and neighbours", "shrinking neighbourhood and learning rate"]),
    ]},
    {"keys": [r"hopfield", r"associative memory"], "q": [
        (2, "explanation", False, "What is meant by associative memory in a Hopfield network?",
         ["recall stored pattern from a noisy or partial input"]),
        (5, "explanation", True, "Explain how a Hopfield network stores and recalls patterns. Write the Hebbian weight rule it uses.",
         ["symmetric weights", "W = sum x x^T with zero diagonal", "asynchronous updates converge to stored pattern"]),
    ]},
    {"keys": [r"generative adversarial", r"\bgans?\b", r"generator", r"discriminator"], "q": [
        (2, "explanation", False, "What is mode collapse in a GAN?",
         ["generator produces limited variety", "fools discriminator with few outputs"]),
        (5, "explanation", True, "Explain the architecture of a Generative Adversarial Network with a neat diagram, describing the roles of the generator and the discriminator.",
         ["noise input to generator", "real vs fake to discriminator", "adversarial training"]),
        (10, "analysis", False, "Write the minimax objective of a GAN and explain how the generator and discriminator are trained alternately. Analyse two common training challenges and how they are addressed.",
         ["min_G max_D objective", "alternating updates", "mode collapse", "non-convergence or vanishing gradients", "remedies"]),
    ]},
    {"keys": [r"variational", r"\bvae"], "q": [
        (2, "explanation", False, "What is the reparameterisation trick in a variational autoencoder?",
         ["z = mu + sigma * epsilon", "allows gradients through sampling"]),
        (5, "comparison", False, "Differentiate between a standard autoencoder and a variational autoencoder in terms of the latent representation and the loss function.",
         ["deterministic vs distribution", "reconstruction vs reconstruction + KL divergence", "VAE can generate new samples"]),
        (10, "explanation", True, "Explain the architecture of a variational autoencoder with a labelled diagram. Write its loss function and explain the role of the KL-divergence term.",
         ["encoder outputs mu and sigma", "sampling with reparameterisation", "decoder", "ELBO = reconstruction - KL"]),
    ]},
    {"keys": [r"synthetic data", r"deepfake", r"style transfer", r"applications of generative"], "q": [
        (5, "evaluation", False, "Evaluate the benefits and risks of using generative models to create synthetic training data and deepfakes. Suggest two safeguards against misuse.",
         ["data augmentation and privacy benefits", "misinformation risks", "watermarking or detection", "consent and policy"]),
    ]},
    {"keys": [r"fundamentals of deep learning", r"artificial neural network", r"biological neuron"], "q": [
        (2, "comparison", False, "Distinguish between a biological neuron and an artificial neuron.",
         ["dendrites, soma, axon vs inputs, weighted sum, activation"]),
        (5, "explanation", True, "Explain the model of an artificial neuron with a labelled diagram and relate each part to a biological neuron.",
         ["inputs and weights", "summation and bias", "activation", "mapping to dendrites, soma, axon"]),
    ]},
    # -------------------------------------------------------- Image processing
    {"keys": [r"digital image", r"pixel", r"resolution", r"colou?r model"], "q": [
        (2, "comparison", False, "Distinguish between spatial resolution and intensity (grey-level) resolution of a digital image.",
         ["number of pixels", "number of grey levels"]),
        (2, "comparison", False, "How does the HSV colour model differ from the RGB colour model?",
         ["additive primaries vs hue, saturation, value", "HSV separates colour from intensity"]),
        (5, "explanation", False, "Explain the RGB, CMY and HSV colour models. State one application where each model is preferred.",
         ["three models described", "display, printing, colour-based segmentation"]),
    ]},
    {"keys": [r"sampling", r"quanti[sz]ation", r"acquisition"], "q": [
        (2, "comparison", False, "Differentiate between sampling and quantisation in image digitisation.",
         ["sampling digitises coordinates", "quantisation digitises amplitude"]),
        (5, "explanation", True, "With a neat diagram, explain how a continuous image is converted into a digital image through sampling and quantisation. State the effect of reducing each.",
         ["grid sampling", "grey-level quantisation", "aliasing or checkerboard", "false contouring"]),
    ]},
    {"keys": [r"intensity transformation", r"\bnegative\b", r"log transform", r"power-?law", r"gamma"], "q": [
        (2, "definition", False, "Write the expression for the power-law (gamma) transformation and state the effect of gamma less than 1.",
         ["s = c r^gamma", "gamma < 1 brightens dark regions"]),
        (5, "explanation", True, "Explain the image negative, log transformation and power-law transformation. Sketch the transformation curve for each.",
         ["s = L - 1 - r", "s = c log(1 + r)", "s = c r^gamma", "three curves"]),
    ]},
    {"keys": [r"histogram"], "q": [
        (2, "definition", False, "What does the histogram of a low-contrast image look like?",
         ["narrow band of grey levels", "concentrated in a small range"]),
        (5, "explanation", False, "Explain histogram equalisation and state why the output histogram is only approximately uniform for digital images.",
         ["cumulative distribution as mapping", "discrete levels merge", "approximately flat"]),
    ]},
    {"keys": [r"geometric transformation", r"rotation", r"scaling", r"translation"], "q": [
        (2, "definition", False, "Write the homogeneous transformation matrix for rotating an image by an angle theta about the origin.",
         ["[[cos, -sin, 0], [sin, cos, 0], [0, 0, 1]]"]),
        (5, "explanation", False, "Explain why interpolation is needed in geometric transformations. Compare nearest-neighbour and bilinear interpolation.",
         ["non-integer source coordinates", "blocky vs smoother results", "computation cost"]),
    ]},
    {"keys": [r"cnn-based representation", r"classical transform"], "q": [
        (5, "comparison", False, "Compare hand-crafted classical image transforms with learned CNN feature representations, giving one advantage and one limitation of each.",
         ["fixed vs learned filters", "interpretability", "data requirements", "task adaptability"]),
    ]},
    {"keys": [r"contrast stretching", r"spatial domain"], "q": [
        (2, "definition", False, "What is contrast stretching? Write the expression for min-max contrast stretching.",
         ["expands the range of intensities", "s = (r - rmin)/(rmax - rmin) (L - 1)"]),
        (5, "comparison", False, "Differentiate between contrast stretching and histogram equalisation, stating when each gives better results.",
         ["linear vs CDF-based mapping", "uniform spread vs adaptive", "noise amplification"]),
    ]},
    {"keys": [r"smoothing", r"sharpening", r"laplacian", r"unsharp", r"spatial filter", r"filtering technique"], "q": [
        (2, "comparison", False, "Why is a median filter preferred to a mean filter for removing salt-and-pepper noise?",
         ["median ignores extreme values", "preserves edges"]),
        (5, "explanation", False, "Explain image sharpening using the Laplacian. Write the 3x3 Laplacian mask and the expression for the sharpened image.",
         ["second derivative highlights edges", "[[0,1,0],[1,-4,1],[0,1,0]]", "g = f - laplacian(f)"]),
        (10, "comparison", False, "(a) Compare smoothing and sharpening spatial filters with respect to purpose, typical masks and effect on edges. (5 marks) (b) Explain unsharp masking and high-boost filtering. (5 marks)",
         ["low-pass vs high-pass", "mean/Gaussian vs Laplacian/Sobel", "g = f + k (f - blur(f))"]),
    ]},
    {"keys": [r"fourier", r"frequency domain"], "q": [
        (2, "explanation", False, "Why is the ideal low-pass filter rarely used in practice?",
         ["sharp cut-off causes ringing artefacts"]),
        (5, "explanation", True, "Explain the steps of filtering an image in the frequency domain using the 2-D discrete Fourier transform, with a block diagram.",
         ["pad and centre", "DFT", "multiply by H(u,v)", "inverse DFT", "crop"]),
        (10, "comparison", True, "Compare ideal, Butterworth and Gaussian low-pass filters in the frequency domain. Sketch their transfer functions and explain which one avoids ringing and why.",
         ["three transfer functions", "cut-off behaviour", "Gaussian no ringing"]),
    ]},
    {"keys": [r"noise model", r"degradation"], "q": [
        (2, "listing", False, "Name any four noise models used in image restoration.",
         ["Gaussian", "salt-and-pepper", "Rayleigh or Erlang", "uniform or exponential"]),
        (5, "explanation", True, "Explain the image degradation and restoration model with a block diagram and write its equation in the spatial and frequency domains.",
         ["g = h * f + n", "G = H F + N", "restoration filter estimates f"]),
    ]},
    {"keys": [r"wiener", r"inverse filtering", r"restoration method"], "q": [
        (2, "explanation", False, "Why does direct inverse filtering amplify noise?",
         ["division by small H(u,v) values blows up N/H"]),
        (5, "comparison", False, "Compare inverse filtering and Wiener filtering for image restoration, writing the transfer function of each.",
         ["F = G/H", "Wiener with noise-to-signal ratio term", "Wiener robust to noise"]),
        (10, "derivation", False, "Derive the expression for the Wiener filter in the frequency domain and explain how it reduces to the inverse filter when noise is absent.",
         ["minimise mean squared error", "H* / (|H|^2 + S_n/S_f)", "S_n = 0 gives 1/H"]),
    ]},
    {"keys": [r"ai-based denoising", r"dncnn", r"super-?resolution", r"esrgan", r"realsr"], "q": [
        (2, "explanation", False, "What is residual learning in DnCNN?",
         ["network predicts the noise", "clean = noisy - predicted noise"]),
        (5, "comparison", False, "Compare classical interpolation-based upscaling with GAN-based super-resolution such as ESRGAN, in terms of output quality and computational cost.",
         ["bicubic smooth but blurry", "ESRGAN sharper textures", "training and inference cost", "possible hallucinated detail"]),
    ]},
    {"keys": [r"edge detection", r"\bsobel", r"prewitt", r"canny"], "q": [
        (2, "listing", False, "Write the 3x3 Sobel masks for detecting horizontal and vertical edges.",
         ["Gx = [[-1,0,1],[-2,0,2],[-1,0,1]]", "Gy transpose pattern"]),
        (5, "comparison", False, "Compare the Sobel and Prewitt edge operators. Why is the Sobel operator less sensitive to noise?",
         ["mask weights", "centre weighting gives smoothing"]),
        (10, "algorithm", True, "Explain the steps of the Canny edge detection algorithm with a flow diagram. Discuss why non-maximum suppression and hysteresis thresholding are needed.",
         ["Gaussian smoothing", "gradient magnitude and direction", "non-maximum suppression", "double threshold and hysteresis"]),
    ]},
    {"keys": [r"threshold", r"\botsu"], "q": [
        (2, "comparison", False, "Distinguish between global and adaptive thresholding.",
         ["single threshold for whole image vs local thresholds", "uneven illumination"]),
        (5, "explanation", False, "Explain Otsu's method for selecting a global threshold, stating the quantity it maximises.",
         ["histogram split into two classes", "maximise between-class variance", "search over all thresholds"]),
    ]},
    {"keys": [r"region growing", r"split", r"merg", r"region-?based segmentation"], "q": [
        (2, "definition", False, "What is a seed point in region growing segmentation?",
         ["starting pixel from which the region expands"]),
        (5, "comparison", False, "Compare region growing with region splitting and merging, stating one advantage of each.",
         ["bottom-up from seeds", "top-down quadtree split then merge", "seed dependence vs blocky boundaries"]),
        (10, "algorithm", True, "Write the region splitting and merging algorithm using a quadtree. Illustrate it on a small image of your choice with a labelled quadtree diagram.",
         ["predicate test", "split until uniform", "merge adjacent similar regions", "quadtree diagram"]),
    ]},
    {"keys": [r"morpholog", r"erosion", r"dilation", r"opening", r"closing"], "q": [
        (2, "comparison", False, "Distinguish between morphological opening and closing.",
         ["opening: erosion then dilation, removes small objects", "closing: dilation then erosion, fills small holes"]),
        (5, "explanation", True, "Explain erosion and dilation of a binary image with a 3x3 structuring element. Illustrate each with a small example drawn on a grid.",
         ["definitions with structuring element", "shrinking vs growing", "grid examples"]),
        (10, "application", False, "A scanned binary document has small noise specks and broken characters. Explain which sequence of morphological operations you would apply to clean it, and justify each step with the effect of the structuring element.",
         ["opening removes specks", "closing joins breaks", "structuring element size and shape", "order justified"]),
    ]},
    {"keys": [r"shape analysis", r"binary image"], "q": [
        (2, "listing", False, "List any four shape descriptors that can be computed from a binary object.",
         ["area", "perimeter", "circularity or compactness", "eccentricity or bounding box"]),
        (5, "explanation", False, "Explain connected-component labelling of a binary image and how it is used to count and measure objects.",
         ["4 or 8 connectivity", "label propagation", "per-object area and centroid"]),
    ]},
    {"keys": [r"semantic segmentation", r"u-?net"], "q": [
        (2, "explanation", False, "What is the purpose of the skip connections in U-Net?",
         ["pass high-resolution features to the decoder", "precise localisation"]),
        (5, "explanation", True, "Explain the encoder-decoder architecture of U-Net with a neat labelled diagram.",
         ["contracting path", "expanding path", "skip connections", "pixel-wise output"]),
        (10, "comparison", False, "Compare classical segmentation (thresholding and region-based methods) with deep-learning segmentation using U-Net in terms of accuracy, data needs, robustness and interpretability. Recommend one approach for segmenting tumours in MRI scans and justify your choice.",
         ["comparison on four criteria", "justified recommendation"]),
    ]},
    {"keys": [r"^feature extraction", r"^descriptor", r"colou?r, texture", r"shape descriptors"], "q": [
        (2, "listing", False, "Give one example each of a colour, a texture and a shape feature used to describe an image region.",
         ["colour histogram or moments", "GLCM contrast or LBP", "area, perimeter or Hu moments"]),
        (5, "explanation", False, "Explain how colour histograms and colour moments are used as features for image retrieval.",
         ["histogram bins", "mean, standard deviation, skewness", "distance-based matching"]),
    ]},
    {"keys": [r"texture analysis", r"glcm", r"co-?occurrence", r"statistical and structural"], "q": [
        (2, "definition", False, "What does a grey-level co-occurrence matrix (GLCM) record?",
         ["frequency of pixel pairs with given grey levels at a given offset"]),
        (5, "comparison", False, "Differentiate between statistical and structural approaches to texture analysis, with one example of each.",
         ["statistical: GLCM, moments", "structural: texture primitives and placement rules"]),
    ]},
    {"keys": [r"object recognition", r"matching technique", r"\bsift\b", r"keypoint"], "q": [
        (2, "explanation", False, "Why should feature descriptors used for object matching be invariant to scale and rotation?",
         ["objects appear at different sizes and orientations"]),
        (5, "explanation", False, "Explain how an object can be recognised by matching local keypoint descriptors between a template and a scene image, including how false matches are rejected.",
         ["detect keypoints", "compute descriptors", "nearest-neighbour matching", "ratio test or RANSAC"]),
    ]},
    {"keys": [r"biomedical", r"satellite", r"industrial automation", r"applications in"], "q": [
        (5, "application", False, "Describe an image-analysis pipeline for one of the following: detecting defects on a production line, or measuring vegetation cover from satellite images. Identify each processing stage.",
         ["acquisition", "pre-processing", "segmentation", "feature extraction", "decision"]),
        (10, "design", False, "Design an image-analysis system to count blood cells in microscope images. Describe each stage, the techniques you would use and how you would evaluate the count accuracy.",
         ["enhancement", "segmentation and separation of touching cells", "counting", "evaluation against manual counts"]),
    ]},
    {"keys": [r"opencv"], "q": [
        (2, "listing", False, "Name the OpenCV functions you would use to read an image, convert it to greyscale and display it.",
         ["cv2.imread", "cv2.cvtColor with COLOR_BGR2GRAY", "cv2.imshow"]),
        (5, "application", False, "Outline an OpenCV program that detects the contours of coins in an image and draws a bounding box around each. Explain the purpose of each step.",
         ["greyscale and blur", "threshold or Canny", "findContours", "boundingRect and rectangle"]),
    ]},
    {"keys": [r"deep feature", r"anomaly detection"], "q": [
        (5, "explanation", False, "Explain how features from a pre-trained ResNet can be used for anomaly detection on images of manufactured parts.",
         ["extract embeddings", "model normal distribution", "distance or density score", "threshold"]),
    ]},
    {"keys": [r"object detection", r"\byolo", r"\bssd\b"], "q": [
        (2, "definition", False, "What is Intersection over Union (IoU) in object detection?",
         ["area of overlap divided by area of union"]),
        (5, "comparison", False, "Compare single-stage detectors such as YOLO and SSD with two-stage detectors such as Faster R-CNN in terms of speed and accuracy.",
         ["one pass vs region proposal + classification", "faster vs more accurate on small objects"]),
        (10, "explanation", True, "Explain how YOLO performs object detection, with a diagram of the grid-based prediction. Describe the role of non-maximum suppression.",
         ["S x S grid", "boxes, confidence and class per cell", "NMS removes duplicates"]),
    ]},
    {"keys": [r"deep learning for image processing", r"introduction to deep learning"], "q": [
        (5, "comparison", False, "Compare a classical image-processing pipeline with an end-to-end deep-learning pipeline for image classification.",
         ["hand-crafted features vs learned", "data and compute needs", "performance"]),
    ]},
    {"keys": [r"image generation", r"gans? \("], "q": [
        (5, "explanation", True, "Explain how a GAN generates new images, with a block diagram of the generator and discriminator.",
         ["noise to image", "discriminator judges real vs fake", "adversarial loss"]),
    ]},
    {"keys": [r"hands-on", r"pytorch", r"tensorflow"], "q": [
        (5, "application", False, "Outline the steps to fine-tune a pre-trained CNN on a small image dataset using PyTorch or TensorFlow, naming the main functions or classes you would use.",
         ["dataset and loader", "load pretrained model", "replace head", "optimiser and loss", "training loop"]),
    ]},
    {"keys": [r"compression", r"huffman", r"run-?length", r"redundancy"], "q": [
        (2, "listing", False, "Name the three types of redundancy exploited in image compression.",
         ["coding", "inter-pixel (spatial)", "psychovisual"]),
        (5, "comparison", False, "Differentiate between lossless and lossy image compression, with one example technique of each.",
         ["exact reconstruction vs approximation", "Huffman or RLE vs JPEG"]),
    ]},
    # ------------------------------------------------------- additional long answers
    {"keys": [r"geometric transformation"], "q": [
        (10, "derivation", False, "(a) Write the homogeneous transformation matrices for translation, scaling and rotation of a 2-D image. (6 marks) (b) Derive the single composite matrix that rotates an image by 30 degrees about the point (50, 50). (4 marks)",
         ["three 3x3 matrices", "translate to origin, rotate, translate back", "composite matrix multiplied in the correct order"]),
    ]},
    {"keys": [r"texture analysis", r"glcm"], "q": [
        (10, "application", False, "Explain how a grey-level co-occurrence matrix is computed for a given offset. For a 4 x 4 image of your own with grey levels 0 to 3, compute the GLCM for the offset (0, 1) and derive its contrast and energy.",
         ["pair counting for the offset", "normalisation", "contrast = sum (i - j)^2 p(i,j)", "energy = sum p(i,j)^2"]),
    ]},
    {"keys": [r"^feature extraction"], "q": [
        (10, "evaluation", False, "(a) Explain colour, texture and shape descriptors, giving one example of each. (6 marks) (b) Recommend a feature set for classifying ripe and unripe fruit images and justify your choice. (4 marks)",
         ["colour histogram or moments", "GLCM or LBP", "area, perimeter or Hu moments", "justified recommendation"]),
    ]},
    {"keys": [r"attention"], "q": [
        (10, "explanation", True, "Explain the attention mechanism in an encoder-decoder model with a neat labelled diagram. Write the equations for the alignment scores, the attention weights and the context vector, and state how attention helps time-series prediction.",
         ["encoder hidden states", "score function", "softmax weights", "context vector", "time-series benefit"]),
    ]},
    {"keys": [r"deep belief", r"\bdbn"], "q": [
        (10, "explanation", True, "Explain the architecture of a Deep Belief Network with a neat labelled diagram. Describe greedy layer-wise pre-training using stacked RBMs and the fine-tuning stage.",
         ["stack of RBMs", "unsupervised layer-wise training", "supervised fine-tuning", "diagram"]),
        (2, "explanation", False, "What is the building block of a Deep Belief Network?",
         ["Restricted Boltzmann Machine"]),
    ]},
    {"keys": [r"intensity transformation"], "q": [
        (10, "explanation", True, "(a) Explain piecewise-linear contrast stretching, grey-level slicing and bit-plane slicing, sketching the transformation for each. (6 marks) (b) State one application of each. (4 marks)",
         ["contrast stretching with control points", "grey-level slicing", "bit-plane slicing", "applications"]),
    ]},
    {"keys": [r"deep learning for image processing", r"transfer learning for feature"], "q": [
        (10, "comparison", False, "(a) Compare a classical image-processing pipeline (hand-crafted features with a classifier) with an end-to-end CNN for image classification in terms of accuracy, data needs, compute and interpretability. (6 marks) (b) Explain how transfer learning reduces the data needed by the CNN approach. (4 marks)",
         ["four-way comparison", "pretrained features reused", "fine-tuning with few images"]),
    ]},
    # ------------------------------------------------------- additional short answers
    {"keys": [r"gradient descent", r"momentum"], "q": [
        (2, "explanation", False, "What is the role of the learning rate in gradient descent? State what happens if it is too large.",
         ["step size of each update", "too large: overshoot or divergence"]),
    ]},
    {"keys": [r"activation function", r"\bsigmoid\b"], "q": [
        (2, "definition", False, "Write the derivative of the sigmoid function in terms of its output.",
         ["sigma'(x) = sigma(x)(1 - sigma(x))"]),
    ]},
    {"keys": [r"regulari[sz]ation", r"\bl2\b"], "q": [
        (2, "explanation", False, "Why is L2 regularisation also called weight decay?",
         ["the update shrinks each weight by a factor every step"]),
    ]},
    {"keys": [r"\badam\b", r"optimi[sz]er"], "q": [
        (2, "explanation", False, "Why does the Adam optimiser apply bias correction to its moment estimates?",
         ["moments start at zero and are biased towards zero early in training"]),
    ]},
    {"keys": [r"convolutional neural", r"\bcnns?\b", r"filters?"], "q": [
        (2, "definition", False, "Write the formula for the spatial output size of a convolution layer in terms of input size, filter size, padding and stride.",
         ["O = (W - F + 2P)/S + 1"]),
        (2, "definition", False, "What is a feature map in a convolutional neural network?",
         ["output of one filter applied over the input", "shows where a feature is detected"]),
    ]},
    {"keys": [r"\bvgg", r"cnn architecture", r"alexnet"], "q": [
        (2, "explanation", False, "Why does VGG stack several 3 x 3 convolutions instead of using one large filter?",
         ["same receptive field with fewer parameters", "more non-linearities"]),
    ]},
    {"keys": [r"\bgru", r"gated recurrent"], "q": [
        (2, "explanation", False, "What is the role of the update gate in a GRU?",
         ["decides how much of the previous hidden state to keep"]),
    ]},
    {"keys": [r"recurrent", r"\brnn", r"vanishing gradient"], "q": [
        (2, "explanation", False, "Why is gradient clipping used when training recurrent neural networks?",
         ["prevents exploding gradients through time"]),
    ]},
    {"keys": [r"generative adversarial", r"\bgans?\b"], "q": [
        (2, "explanation", False, "What is the role of the discriminator in a GAN?",
         ["classifies real versus generated samples", "provides the training signal to the generator"]),
    ]},
    {"keys": [r"variational", r"\bvae"], "q": [
        (2, "explanation", False, "What is the purpose of the KL-divergence term in the loss of a variational autoencoder?",
         ["keeps the latent distribution close to the prior", "makes the latent space smooth for sampling"]),
    ]},
    {"keys": [r"autoencoder", r"denoising"], "q": [
        (2, "comparison", False, "How is a denoising autoencoder trained differently from a vanilla autoencoder?",
         ["input is corrupted", "target is the clean input"]),
    ]},
    {"keys": [r"pixel", r"digital image", r"resolution"], "q": [
        (2, "comparison", False, "Distinguish between 4-connectivity and 8-connectivity of pixels.",
         ["horizontal and vertical neighbours vs also diagonal neighbours"]),
    ]},
    {"keys": [r"sampling", r"quanti[sz]ation"], "q": [
        (2, "explanation", False, "What is false contouring and which digitisation step causes it?",
         ["visible bands in smooth regions", "too few grey levels (coarse quantisation)"]),
    ]},
    {"keys": [r"smoothing", r"filtering technique", r"spatial filter"], "q": [
        (2, "definition", False, "Write the 3 x 3 averaging (box) filter mask and state its effect on an image.",
         ["all coefficients 1/9", "blurs and reduces noise"]),
    ]},
    {"keys": [r"noise model", r"degradation"], "q": [
        (2, "definition", False, "What is the point spread function of an imaging system?",
         ["response of the system to a point source", "the degradation function h"]),
    ]},
    {"keys": [r"edge detection", r"canny"], "q": [
        (2, "explanation", False, "What is hysteresis thresholding in the Canny edge detector?",
         ["two thresholds", "weak edges kept only if connected to strong edges"]),
    ]},
    {"keys": [r"morpholog", r"dilation", r"erosion"], "q": [
        (2, "explanation", False, "What is the effect of increasing the size of the structuring element in erosion?",
         ["removes larger objects and shrinks boundaries more"]),
    ]},
    {"keys": [r"texture analysis", r"glcm"], "q": [
        (2, "listing", False, "List any three texture features that can be derived from a GLCM.",
         ["contrast", "energy", "homogeneity or entropy or correlation"]),
    ]},
    {"keys": [r"object recognition", r"matching technique"], "q": [
        (2, "definition", False, "What is template matching in image analysis?",
         ["sliding a template over the image and measuring similarity at each position"]),
    ]},
    {"keys": [r"mobilenet", r"cnn architecture"], "q": [
        (2, "explanation", False, "How does a depthwise separable convolution in MobileNet reduce computation?",
         ["depthwise per-channel filtering followed by 1 x 1 pointwise convolution"]),
    ]},
    # ------------------------------------------------------- long answers at L3-L4
    {"keys": [r"overfitting", r"underfitting", r"early stopping"], "q": [
        (10, "analysis", True, "During training, the training loss keeps falling while the validation loss starts rising after epoch 15. Analyse what is happening, sketch the two curves, and explain how early stopping, dropout and data augmentation would each change them.",
         ["overfitting after epoch 15", "sketch of diverging curves", "effect of each remedy on the curves"]),
    ]},
    {"keys": [r"autoencoder"], "q": [
        (10, "analysis", False, "Analyse how the size of the bottleneck layer affects the reconstruction quality and the usefulness of the representation learned by an autoencoder. Compare undercomplete and overcomplete autoencoders and explain how regularisation makes the overcomplete case useful.",
         ["small bottleneck: compression, possible underfitting", "large bottleneck: identity mapping risk", "sparse or denoising regularisation"]),
    ]},
    {"keys": [r"variational", r"\bvae", r"generative adversarial", r"\bgans?\b"], "q": [
        (10, "comparison", False, "Compare GANs and variational autoencoders as generative models in terms of training objective, sample quality, structure of the latent space and training stability. For each, name one application where it is the better choice.",
         ["adversarial vs ELBO objective", "sharper vs blurrier samples", "structured latent space in VAE", "stability", "applications"]),
    ]},
    {"keys": [r"\blstm", r"\bgru", r"recurrent", r"\brnn"], "q": [
        (10, "comparison", True, "Compare a simple RNN, an LSTM and a GRU in terms of gating, memory, number of parameters and ability to learn long-term dependencies. Draw the cell of each.",
         ["no gates vs three vs two", "cell state in LSTM", "parameter counts", "long-term dependency handling", "three cell diagrams"]),
    ]},
    {"keys": [r"cnn architecture", r"lenet", r"alexnet", r"\bvgg", r"resnet"], "q": [
        (10, "comparison", False, "Compare LeNet, AlexNet, VGG-16 and ResNet in a table covering depth, filter sizes, approximate number of parameters and the key innovation each introduced.",
         ["LeNet: small, 5x5 filters", "AlexNet: ReLU, dropout, GPUs", "VGG: stacked 3x3", "ResNet: residual connections"]),
    ]},
    {"keys": [r"object detection", r"\byolo", r"\bssd\b"], "q": [
        (10, "comparison", False, "Compare YOLO, SSD and Faster R-CNN in terms of architecture, speed and accuracy on small objects. Recommend one for real-time traffic monitoring and justify the choice.",
         ["single-shot vs two-stage", "speed and accuracy trade-off", "small-object handling", "justified recommendation"]),
    ]},
    {"keys": [r"edge detection", r"\bsobel", r"prewitt", r"canny"], "q": [
        (10, "comparison", False, "Compare the Sobel, Prewitt and Canny edge detectors in terms of noise sensitivity, edge localisation, edge thickness and computational cost. Explain which you would use on a noisy X-ray image and why.",
         ["Sobel smooths more than Prewitt", "Canny thin, well-localised edges", "cost", "justified choice"]),
    ]},
    {"keys": [r"resolution", r"sampling", r"quanti[sz]ation"], "q": [
        (10, "analysis", False, "Analyse the effect on image quality of (i) reducing spatial resolution while keeping 256 grey levels and (ii) reducing grey levels while keeping the spatial resolution. Describe the artefacts produced in each case and the minimum values acceptable for a medical image.",
         ["checkerboard or aliasing", "false contouring", "trade-off", "justified minimum values"]),
    ]},
    {"keys": [r"cnn architecture", r"mobilenet"], "q": [
        (10, "evaluation", False, "Evaluate VGG, ResNet and MobileNet for an image-classification app that must run on a mobile phone, considering accuracy, model size and latency. Justify which you would deploy.",
         ["accuracy comparison", "parameters and size", "latency", "MobileNet justified for mobile"]),
    ]},
]
