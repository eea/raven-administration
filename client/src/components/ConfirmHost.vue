<script setup>
// Shows the question asked with helpers/ask.js. Mounted once, in App.vue.
import Confirm from "./Confirm.vue";
import { answer, question } from "../helpers/ask";
</script>

<template>
  <Confirm class="fixed!" :show="!!question" :title="question?.title" :text="question?.text" :ok-text="question?.okText" :cancel-text="question?.cancelText" :danger="question?.danger" @ok="answer(true)" @close="answer(false)" />
</template>
