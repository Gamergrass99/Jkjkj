'use strict';

process.env.OPENWII_ANDROID_STATE = process.argv[2];
process.env.NO_OPEN = '1';
require('./server.js');
