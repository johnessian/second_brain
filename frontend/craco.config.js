// Craco config to fix ENAMETOOLONG webpack issue
// See: https://github.com/webpack/webpack/issues/12883

module.exports = {
  webpack: {
    configure: (webpackConfig) => {
      // Shorten the hot update filenames to avoid ENAMETOOLONG errors
      if (webpackConfig.output) {
        webpackConfig.output.hotUpdateChunkFilename = '[id].[fullhash].hot-update.js';
        webpackConfig.output.hotUpdateMainFilename = '[runtime].[fullhash].hot-update.json';
      }

      // Also set a shorter chunk filename pattern
      if (webpackConfig.output && !webpackConfig.output.chunkFilename) {
        webpackConfig.output.chunkFilename = 'static/js/[name].[contenthash:8].chunk.js';
      }

      // Disable babel-loader caching to avoid long cache filenames
      webpackConfig.module.rules.forEach((rule) => {
        if (rule.oneOf) {
          rule.oneOf.forEach((oneOfRule) => {
            if (
              oneOfRule.loader &&
              oneOfRule.loader.includes('babel-loader')
            ) {
              oneOfRule.options = {
                ...oneOfRule.options,
                cacheDirectory: false,
              };
            }
          });
        }
      });

      // Disable filesystem cache
      webpackConfig.cache = false;

      return webpackConfig;
    },
  },
};
