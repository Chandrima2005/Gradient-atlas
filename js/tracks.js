// The five stages of the data science pathway.
// To open a stage when its material is ready: set status to 'live' and give it an href (a route key, see js/paths.js).
// The module lists for stages marked 'soon' are a planned outline and can be edited freely.
export const TRACKS = [
  {
    id: 'python', n: 1, title: 'Python', v: '--p1', status: 'live', href: 'py/route',
    sub: 'The language everything else is written in, from the basics to concurrency.',
    mods: ['Fundamentals', 'Objects and data types', 'Operators', 'Flow control', 'Built-in data types', 'Functions', 'Exceptions', 'Logging and debugging', 'Modules and packages', 'OOP foundations', 'Object relationships', 'Inheritance and MRO', 'Special methods', 'Iterators and generators', 'Regular expressions', 'File handling', 'Concurrency', 'Databases', 'Memory and GC', 'Pydantic'],
    stats: '20 chapters · ~10 h',
  },
  {
    id: 'libs', n: 2, title: 'Python libraries', v: '--p3', status: 'live', href: 'libs/route',
    sub: 'The data toolkit: NumPy, pandas, Matplotlib, Seaborn and SciPy, ending in a full analysis project.',
    mods: ['NumPy arrays', 'Indexing and views', 'Maths and broadcasting', 'Linear algebra and simulation', 'Series and DataFrames', 'Loading and filtering', 'Cleaning data', 'Grouping, joining, reshaping', 'Dates and time series', 'Matplotlib', 'Seaborn', 'SciPy essentials', 'Coffee-shop project'],
    stats: '13 chapters · ~5 h',
  },
  {
    id: 'ml', n: 3, title: 'Machine learning', v: '--p4', status: 'live', href: 'route-ml',
    sub: 'Every classic algorithm built from scratch, then checked against scikit-learn.',
    mods: ['Maths foundations', 'Data and features', 'Model evaluation', 'Linear and logistic regression', 'Trees and ensembles', 'SVMs and k-NN', 'Clustering', 'Tuning and deployment'],
    stats: '24 chapters · ~16 h',
  },
  {
    id: 'dl', n: 4, title: 'Deep learning', v: '--p2', status: 'soon',
    sub: 'Neural networks, from one neuron to transformers.',
    mods: ['Neurons and activations', 'Backpropagation by hand', 'Training and optimisers', 'PyTorch basics', 'CNNs for images', 'RNNs and LSTMs', 'Attention', 'Transformers'],
  },
  {
    id: 'genai', n: 5, title: 'Generative AI', v: '--p5', status: 'soon',
    sub: 'LLMs, prompting, RAG and LangChain.',
    mods: ['How LLMs work', 'Tokens and embeddings', 'Prompt engineering', 'Vector databases', 'RAG', 'LangChain basics', 'Chains and memory', 'Agents and tools', 'Evaluating LLM apps'],
  },
];
export const TRACK = Object.fromEntries(TRACKS.map(t => [t.id, t]));
