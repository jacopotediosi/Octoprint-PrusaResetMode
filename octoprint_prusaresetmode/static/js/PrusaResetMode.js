/*
 * View model for OctoPrint-PrusaResetMode
 *
 * Author: Jacopo Tediosi
 * License: AGPLv3
 */

/* global $, ko, OctoPrint, OCTOPRINT_VIEWMODELS, PNotify */

$(function () {
  const PLUGIN_IDENTIFIER = 'PrusaResetMode'

  function PrusaResetModeViewModel (parameters) {
    const self = this

    self.loginState = parameters[0]
    self.access = parameters[1]

    self.isReady = ko.observable()

    self.noticeResolvers = {}

    self.fromCurrentData = self.fromHistoryData = function (data) {
      self.isReady(data.state.flags.ready)
    }

    self.onDataUpdaterPluginMessage = function (plugin, data) {
      const resolveNotice = plugin === PLUGIN_IDENTIFIER && self.noticeResolvers[data.semicolonCommand]
      if (resolveNotice) {
        resolveNotice('success', data.message)
      }
    }

    self.sendSemicolonCommand = function (_data, event) {
      const { semicolonCommand, label, confirmation, responseTimeout } = event.currentTarget.dataset

      if (self.noticeResolvers[semicolonCommand] || (confirmation && !window.confirm(confirmation))) {
        return
      }

      const notice = new PNotify({
        title: 'Prusa Reset Mode',
        title_escape: true,
        text: label + '\nWaiting for the printer response...',
        text_escape: true,
        addclass: 'prusaresetmode-notice',
        type: 'info',
        hide: false
      })

      const resolveNotice = function (type, text) {
        if (self.noticeResolvers[semicolonCommand] === resolveNotice) {
          delete self.noticeResolvers[semicolonCommand]
          notice.update({ text: label + '\n' + text, type, hide: true })
        }
      }
      self.noticeResolvers[semicolonCommand] = resolveNotice

      setTimeout(function () {
        resolveNotice('error', 'No response received from the printer.')
      }, responseTimeout * 1000)

      OctoPrint.simpleApiCommand(PLUGIN_IDENTIFIER, 'sendSemicolonCommand', { semicolonCommand })
        .fail(function (jqXHR) {
          const error = (jqXHR.responseJSON && jqXHR.responseJSON.error) || 'Error sending the command.'
          resolveNotice('error', error)
        })
    }
  }

  OCTOPRINT_VIEWMODELS.push({
    construct: PrusaResetModeViewModel,
    dependencies: ['loginStateViewModel', 'accessViewModel'],
    elements: ['#tab_plugin_PrusaResetMode']
  })
})
